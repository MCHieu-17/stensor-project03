"""Render props from the code-built fallback spec, with silent per-sentence audio (no LLM, no TTS).

    uv run --all-packages python scripts/motion_check.py /tmp/motion-check
    cd services/tools/renderer && npx tsx scripts/motion-check.ts /tmp/motion-check

The second step renders the video and prints how much of it moves (moving share, longest still stretch),
measured by the same frame-difference code that analyses the sample videos. Compare with the rules in
the format's ``motion`` section and with the numbers of the sample video.
"""

import json
import struct
import sys
import wave
from pathlib import Path

from marketing_producer.director.fallback import fallback_spec
from marketing_producer.spec.credit import credit_line
from marketing_producer.spec.motion import lint_motion, longest_static, sentence_times, shot_times
from marketing_producer.video.build import build_explainer_props
from marketing_producer.voice.script import build_script
from stensor_contracts.marketing import SceneAudio
from stensor_contracts.marketing.format import default_format_profile
from stensor_contracts.marketing.video import PlanVariant

root = Path(sys.argv[1])
root.mkdir(parents=True, exist_ok=True)
profile = default_format_profile()
chapters = [
    (
        "MỞ ĐẦU",
        "Bạn có tin một bộ điều khiển chỉ có 867 tham số vẫn lái được robot không? Nghe thì khó tin, nhưng điều đó đã xảy ra từ năm 2018. Hôm nay mình giải thích vì sao nó hiệu quả.",
    ),
    (
        "VẤN ĐỀ",
        "Các mô hình lớn thường cần hàng tỷ tham số, vì vậy chúng chậm và rất tốn điện. Robot nhỏ thì không đủ sức chạy chúng ngay trên thân máy. Đó là điểm nghẽn khiến nhiều dự án dừng lại.",
    ),
    (
        "CÁCH LÀM",
        "Ý tưởng là học thế giới trước, rồi mới học cách hành động. Mô hình thế giới tự dự đoán điều gì sẽ xảy ra tiếp theo. Bộ điều khiển chỉ cần đọc dự đoán đó và chọn một hành động.",
    ),
    (
        "BẰNG CHỨNG",
        "Nhóm nghiên cứu thử trên một trò chơi đua xe với 867 tham số. Kết quả là xe vượt qua nhiều vòng mà không cần huấn luyện thêm. Đây là con số khiến cả cộng đồng bất ngờ.",
    ),
    (
        "Ý NGHĨA",
        "Điều này mở ra cách làm AI nhỏ gọn hơn rất nhiều. Một chiếc laptop bình thường cũng đủ để thử nghiệm ý tưởng. Chi phí thấp nghĩa là nhiều người hơn được tham gia.",
    ),
    (
        "KẾT",
        "Tóm lại, mô hình lớn chưa chắc đã tốt hơn mô hình thông minh. Hãy bình luận nếu bạn muốn xem bản thử nghiệm thật. Theo dõi để không bỏ lỡ video tiếp theo.",
    ),
]
variant = PlanVariant.model_validate(
    {
        "angle": "Giải thích cơ chế bằng ví dụ đời thường.",
        "title": "Bộ điều khiển 867 tham số",
        "hook": "Bạn có tin một bộ điều khiển rất nhỏ không?",
        "captions": [
            {
                "platform": p,
                "caption": "Mô hình nhỏ mà hiệu quả. Xem hết để hiểu cơ chế.",
                "hashtags": ["ai", "congnghe", "stensor"],
            }
            for p in ("tiktok", "reels", "shorts")
        ],
        "whyItWorks": "Mở bằng một con số bất ngờ.",
        "estDurationSec": 80,
        "outline": [
            {"label": label, "narration": n, "visualIdea": "Card minh hoạ.", "visualKind": k}
            for (label, n), k in zip(
                chapters, ["analogy", "define", "flow", "stat", "list", "cta"], strict=True
            )
        ],
    }
)
script = build_script([c.narration for c in variant.outline], profile)


def silent(path: Path, sec: float, rate=16000):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(struct.pack("<h", 0) * int(rate * sec))


audio = []
for ci, ch in enumerate(script):
    for si, s in enumerate(ch.sentences):
        dur = max(1.0, len(s.display.split()) / 2.45)
        f = f"cache/tts/m4-{ci}-{si}.wav"
        silent(root / f, dur)
        audio.append(
            SceneAudio(index=ci, sentence=si, cache_key=f"{ci}{si}", file=f, duration_sec=dur)
        )
spec = fallback_spec(variant, profile, script, audio)
props = build_explainer_props(
    spec, audio, profile, script=script, credit=credit_line(variant, profile)
)
(root / "props.json").write_text(json.dumps(props.wire(), ensure_ascii=False))
print(
    "chapters",
    len(props.chapters),
    "frames",
    sum(c.duration_in_frames for c in props.chapters),
    "shots",
    [len(c.shots) for c in props.chapters],
    "layouts",
    [[s.scene.layout for s in c.shots] for c in props.chapters],
)


for i, ch in enumerate(spec.chapters):
    clips = [a for a in audio if a.index == i]
    times = sentence_times(script[i], clips, profile.timing.words_per_second)
    dur = times[-1].start + times[-1].duration + profile.timing.tail_sec
    st = shot_times(ch, times, dur)
    print(
        i + 1,
        "dur",
        round(dur, 1),
        "predicted static",
        longest_static(st, dur),
        "lint",
        lint_motion(ch, i + 1, profile.motion, times, dur),
    )
    for t in st:
        print(
            "   shot",
            t.index,
            round(t.start, 1),
            round(t.end, 1),
            t.scene.layout,
            [round(e, 1) for e in t.events],
            "cues",
            [(c.phrase, c.effect) for c in t.motion.cues],
        )
