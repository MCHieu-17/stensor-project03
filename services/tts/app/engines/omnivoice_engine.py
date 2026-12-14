from __future__ import annotations

import inspect
import logging
import os
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ..audio import write_wav
from ..config import ASSETS_DIR, MODELS_DIR, env_int, env_str
from .base import Engine, EngineError, Voice

log = logging.getLogger("tts.omnivoice")

REF_TEXT = (
    "Xin chào, mình là giọng đọc tiếng Việt của kênh stensor. "
    "Hôm nay mình sẽ demo một đoạn có cả từ tiếng Anh như world model và robot."
)

# Voice design is trained on Chinese/English; we still use short English
# attribute strings, then freeze the generated Vietnamese reference clip.
PRESETS: List[Dict[str, Any]] = [
    {
        "id": "nu-bac-tin-tuc",
        "label": "Nữ Bắc · Tin tức",
        "gender": "nữ",
        "region": "Bắc",
        "instruct": "female, young adult, low pitch",
    },
    {
        "id": "nam-bac-ke-chuyen",
        "label": "Nam Bắc · Kể chuyện",
        "gender": "nam",
        "region": "Bắc",
        "instruct": "male, middle-aged, very low pitch",
    },
    {
        "id": "nu-nam-quang-cao",
        "label": "Nữ Nam · Quảng cáo",
        "gender": "nữ",
        "region": "Nam",
        "instruct": "female, young adult, moderate pitch",
    },
    {
        "id": "nam-nam-nang-luong",
        "label": "Nam Nam · Năng lượng",
        "gender": "nam",
        "region": "Nam",
        "instruct": "male, young adult, high pitch",
    },
    {
        "id": "nu-trung-tinh-tech",
        "label": "Nữ trung tính · Tech",
        "gender": "nữ",
        "region": None,
        "instruct": "female, middle-aged, moderate pitch",
    },
    {
        "id": "nam-tre-tiktok",
        "label": "Nam trẻ · TikTok",
        "gender": "nam",
        "region": None,
        "instruct": "male, young adult, moderate pitch",
    },
]


def _to_float32(audio: Any) -> np.ndarray:
    data = np.asarray(audio, dtype=np.float32)
    if data.ndim > 1:
        data = data.reshape(-1)
    return data.astype(np.float32)


class OmniVoiceEngine(Engine):
    id = "omnivoice"
    label = "OmniVoice"
    requires_gpu = True
    license = "CC-BY-NC 4.0 (weights)"
    commercial_use = False
    note = "24 kHz. Weights CC-BY-NC — không dùng cho nội dung thương mại."
    sample_rate = 24000

    def __init__(self) -> None:
        self._model: Any = None
        self._lock = threading.Lock()
        self._synth_lock = threading.Lock()
        self._voice_dir = MODELS_DIR / "omnivoice" / "voices"
        self._prompt_dir = MODELS_DIR / "omnivoice" / "prompts"
        self._prompts: Dict[str, Any] = {}
        self._ref_lock = threading.Lock()

    # ---------------------------------------------------------------- probe

    def probe(self) -> Tuple[bool, Optional[str]]:
        allow_cpu = env_str("OMNIVOICE_ALLOW_CPU") == "1"
        has_cuda = False
        try:
            import torch

            has_cuda = bool(torch.cuda.is_available())
        except Exception as exc:  # pragma: no cover
            return False, f"Chưa cài PyTorch: {exc}"
        if not has_cuda and not allow_cpu:
            return False, "Cần GPU NVIDIA. Đặt OMNIVOICE_ALLOW_CPU=1 nếu chấp nhận chạy rất chậm."
        try:
            import omnivoice  # noqa: F401
        except Exception as exc:  # pragma: no cover
            return False, f"Chưa cài gói omnivoice: {exc}"
        if not self.commercial_use and env_str("OMNIVOICE_COMMERCIAL_ACK") != "1":
            return (
                True,
                "Weights OmniVoice là CC-BY-NC (phi thương mại). Đặt "
                "OMNIVOICE_COMMERCIAL_ACK=1 để xác nhận bạn đã đọc license.",
            )
        return True, None

    # ---------------------------------------------------------------- model

    def _device(self) -> str:
        try:
            import torch

            if torch.cuda.is_available():
                return "cuda:0"
        except Exception:  # pragma: no cover
            pass
        if env_str("OMNIVOICE_ALLOW_CPU") == "1":
            return "cpu"
        raise EngineError("Không có GPU NVIDIA cho OmniVoice.")

    def _instance(self) -> Any:
        if self._model is not None:
            return self._model
        with self._lock:
            if self._model is not None:
                return self._model
            try:
                import torch
                from omnivoice import OmniVoice
            except Exception as exc:  # pragma: no cover
                raise EngineError(f"Không import được omnivoice: {exc}") from exc

            model_name = env_str("OMNIVOICE_MODEL", "k2-fsa/OmniVoice")
            device = self._device()
            dtype = torch.float16 if device.startswith("cuda") else torch.float32
            try:
                # transformers >=5 loads custom kernels (kernels-community/rotary)
                # from the model publisher and requires an explicit opt-in.
                self._model = OmniVoice.from_pretrained(
                    model_name,
                    device_map=device,
                    dtype=dtype,
                    trust_remote_code=True,
                    allow_all_kernels=True,
                )
            except TypeError:
                self._model = OmniVoice.from_pretrained(
                    model_name,
                    device_map=device,
                    dtype=dtype,
                    trust_remote_code=True,
                )
            except Exception as exc:  # pragma: no cover
                raise EngineError(f"Không tải được OmniVoice ({model_name}): {exc}") from exc
            log.info("đã tải OmniVoice %s trên %s", model_name, device)
        return self._model

    # --------------------------------------------------------------- voices

    def voices(self) -> List[Voice]:
        return [
            Voice(
                id=preset["id"],
                label=preset["label"],
                gender=preset["gender"],
                region=preset["region"],
                character="thiết kế",
                tags=[tag for tag in (preset["gender"], preset["region"], "thiết kế") if tag],
            )
            for preset in PRESETS
        ]

    def _preset(self, voice_id: str) -> Dict[str, Any]:
        for preset in PRESETS:
            if preset["id"] == voice_id:
                return preset
        raise EngineError(f"OmniVoice không có giọng '{voice_id}'.")

    # ------------------------------------------------------------ reference

    def _ref_paths(self, voice_id: str) -> Tuple[Path, Path]:
        bundled = ASSETS_DIR / "omnivoice" / f"{voice_id}.wav"
        if bundled.exists():
            return bundled, bundled.with_suffix(".txt")
        generated = self._voice_dir / f"{voice_id}.wav"
        return generated, generated.with_suffix(".txt")

    def _ensure_reference(self, preset: Dict[str, Any]) -> Tuple[Path, str]:
        wav_path, txt_path = self._ref_paths(preset["id"])
        if wav_path.exists():
            text = txt_path.read_text(encoding="utf-8").strip() if txt_path.exists() else REF_TEXT
            return wav_path, text

        with self._ref_lock:
            if wav_path.exists():
                return wav_path, REF_TEXT
            model = self._instance()
            signature = inspect.signature(model.generate)
            if "instruct" not in signature.parameters:
                raise EngineError(
                    "Bản omnivoice đang cài không hỗ trợ voice design (tham số 'instruct'). "
                    f"Hãy đặt file mẫu tại {self._voice_dir / (preset['id'] + '.wav')} "
                    "kèm file .txt cùng tên chứa transcript."
                )
            kwargs: Dict[str, Any] = {"text": REF_TEXT, "instruct": preset["instruct"]}
            if "language" in signature.parameters:
                kwargs["language"] = "vi"
            elif "language_id" in signature.parameters:
                kwargs["language_id"] = "vi"
            if "speed" in signature.parameters:
                kwargs["speed"] = 0.95
            try:
                audio = model.generate(**kwargs)
            except Exception as exc:  # pragma: no cover
                raise EngineError(f"Không tạo được giọng mẫu {preset['id']}: {exc}") from exc
            clip = _to_float32(audio[0] if isinstance(audio, (list, tuple)) else audio)
            write_wav(wav_path, clip, self.sample_rate)
            txt_path.write_text(REF_TEXT, encoding="utf-8")
            log.info("đã tạo giọng mẫu OmniVoice: %s", wav_path)
            return wav_path, REF_TEXT

    def _prompt(self, preset: Dict[str, Any]) -> Any:
        voice_id = preset["id"]
        if voice_id in self._prompts:
            return self._prompts[voice_id]

        model = self._instance()
        wav_path, ref_text = self._ensure_reference(preset)
        prompt_path = self._prompt_dir / f"{voice_id}.pt"

        prompt = None
        if prompt_path.exists():
            try:
                from omnivoice import VoiceClonePrompt

                prompt = VoiceClonePrompt.load(str(prompt_path))
            except Exception as exc:  # pragma: no cover
                log.warning("không đọc được prompt %s: %s", prompt_path, exc)

        if prompt is None:
            try:
                prompt = model.create_voice_clone_prompt(
                    ref_audio=str(wav_path),
                    ref_text=ref_text,
                )
            except Exception as exc:  # pragma: no cover
                raise EngineError(f"Không tạo được prompt giọng {voice_id}: {exc}") from exc
            try:
                prompt_path.parent.mkdir(parents=True, exist_ok=True)
                prompt.save(str(prompt_path))
            except Exception as exc:  # pragma: no cover
                log.warning("không lưu được prompt %s: %s", prompt_path, exc)

        self._prompts[voice_id] = prompt
        return prompt

    # ----------------------------------------------------------------- synth

    def synth(self, text: str, voice: Optional[str], speed: float) -> Tuple[np.ndarray, int]:
        preset = self._preset(voice or PRESETS[0]["id"])
        model = self._instance()

        with self._synth_lock:
            prompt = self._prompt(preset)
            kwargs: Dict[str, Any] = {"text": text, "voice_clone_prompt": prompt}
            signature = inspect.signature(model.generate)
            if "speed" in signature.parameters:
                kwargs["speed"] = float(speed or 1.0)
            if "num_step" in signature.parameters:
                kwargs["num_step"] = env_int("OMNIVOICE_STEPS", 32)
            if "language" in signature.parameters:
                kwargs["language"] = "vi"
            elif "language_id" in signature.parameters:
                kwargs["language_id"] = "vi"

            try:
                audio = model.generate(**kwargs)
            except Exception as exc:  # pragma: no cover
                raise EngineError(f"OmniVoice lỗi khi tổng hợp: {exc}") from exc

        clip = _to_float32(audio[0] if isinstance(audio, (list, tuple)) else audio)
        return clip, self.sample_rate

    # ---------------------------------------------------------------- unload

    def unload(self) -> None:
        self._prompts.clear()
        self._model = None
        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:  # pragma: no cover
            pass
