import pytest
from marketing_planner.limits import PlanLimits
from stensor_contracts.marketing.format import default_format_profile
from stensor_contracts.marketing.video import PlanVariant

# Exactly 30 words, ~150 characters: inside the 28–45 / 260 budget.
BASE_TEXT = (
    "Đây là một câu giải thích ngắn gọn về công nghệ. Nó cho thấy cách hệ thống học từ dữ liệu, "
    "đưa ra dự đoán trong thực tế hằng ngày."
)


# A chapter this long breaks the hard cap (what the voice can say in `chapterSecMax` seconds).
OVER_WORDS = PlanLimits.from_profile(default_format_profile()).chapter_words_hard_max + 16


def words_text(count: int, word: str = "từ") -> str:
    return " ".join([word] * count)


def three_captions(
    caption: str = "Công nghệ này đơn giản hơn bạn tưởng. Xem hết để hiểu cơ chế và giới hạn của nó.",
    hashtags: tuple[str, ...] = ("ai", "congnghe", "stensor"),
) -> list[dict]:
    return [
        {"platform": p, "caption": caption, "hashtags": list(hashtags)}
        for p in ("tiktok", "reels", "shorts")
    ]


def valid_variant(**overrides) -> PlanVariant:
    data = {
        "angle": "Giải thích cơ chế bằng ví dụ đời thường.",
        "title": "Hiểu nhanh trong hai phút",
        "hook": "Bạn có bao giờ tự hỏi công nghệ này hoạt động thế nào?",
        "captions": three_captions(),
        "whyItWorks": "Hook bằng câu hỏi và lời hứa giải thích rõ ràng.",
        "estDurationSec": 100,
        "outline": [
            {
                "label": f"CHƯƠNG {i + 1}",
                "narration": BASE_TEXT,
                "visualIdea": "Card minh hoạ đơn giản.",
                **({"source": "nguồn minh hoạ"} if i == 4 else {}),
            }
            for i in range(8)
        ],
    }
    data.update(overrides)
    return PlanVariant.model_validate(data)


@pytest.fixture(scope="session")
def profile():
    return default_format_profile()


@pytest.fixture(scope="session")
def limits(profile):
    return PlanLimits.from_profile(profile)


@pytest.fixture
def variant():
    return valid_variant()


def with_chapter(variant: PlanVariant, index: int, **fields) -> PlanVariant:
    outline = list(variant.outline)
    outline[index] = outline[index].model_copy(update=fields)
    return variant.model_copy(update={"outline": outline})
