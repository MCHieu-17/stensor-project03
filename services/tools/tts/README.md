# TTS tool

Tool dùng chung: tổng hợp giọng Việt (có chen tiếng Anh) bằng model mã nguồn mở, kèm
**forced alignment** trả về timestamp từng ký tự theo format `/with-timestamps` của ElevenLabs.
Theo **Agent Contract** như mọi service khác (`/manifest`, `/v1/tasks`): agent gọi nó qua
`ToolClient` của `packages/agent-kit`.

## Engine

| Engine | License | Giọng | Thiết bị | Ghi chú |
|---|---|---|---|---|
| `vieneu` — VieNeu-TTS v3 Turbo | Apache-2.0 | 23 preset (3 miền) | CPU (ONNX) | 48 kHz, code-switch Việt–Anh |
| `zerotts` — ZeroTTS | MIT | 8 preset | CPU (ONNX) | 48 kHz, WER thấp trong benchmark công khai |
| `omnivoice` — OmniVoice | **CC-BY-NC** (weights) | 6 giọng thiết kế | **GPU** | 24 kHz, chất lượng clone tốt |

> ⚠️ **OmniVoice**: code Apache-2.0 nhưng **weights CC-BY-NC** — không dùng cho
> nội dung thương mại. Engine vẫn bật để thử nghiệm nội bộ; đặt
> `OMNIVOICE_COMMERCIAL_ACK=1` để tắt cảnh báo trong catalog.

## Chạy

```bash
# CPU + mọi engine (OmniVoice sẽ báo thiếu GPU nếu không có)
docker compose up -d tts

# Tải trước weights (~10 GB) để lần render đầu không phải chờ
docker compose run --rm --no-deps tts python -m app.pull_models

# Kiểm tra (mọi route trừ /health và /manifest cần token: TTS_TOKEN trong .env)
curl http://127.0.0.1:8100/manifest
curl -H "Authorization: Bearer $TTS_TOKEN" http://127.0.0.1:8100/engines
```

Build trực tiếp khi cần chỉnh:

```bash
# máy không có GPU: bỏ torch + OmniVoice (image nhỏ hơn ~2.5GB)
docker build -f services/tools/tts/Dockerfile --build-arg INSTALL_OMNIVOICE=0 -t stensor-tts .

# driver CUDA mới hơn / cũ hơn: chọn wheel tương ứng (cu126 hoặc cu128)
docker build -f services/tools/tts/Dockerfile --build-arg TORCH_INDEX=https://download.pytorch.org/whl/cu128 -t stensor-tts .
```

Nếu pip báo xung đột phiên bản giữa `vieneu` và `omnivoice`, build với
`INSTALL_OMNIVOICE=0` (chỉ VieNeu + ZeroTTS) rồi thêm engine còn lại sau khi pin
được phiên bản phù hợp.

Chạy trực tiếp khi dev (Python 3.11+, `pip install -r requirements-core.txt`, các engine bạn muốn,
và hai package dùng chung `pip install ../../../packages/contracts ../../../packages/agent-kit`):

```bash
cd services/tools/tts
MODELS_DIR=../../../storage/models/tts STORAGE_ROOT=../../../storage uvicorn app.main:app --port 8000
```

Không đặt `INTERNAL_TOKEN` thì token là `dev-internal-token` (chỉ dùng khi dev; trong compose
`REQUIRE_SECRETS=1` khiến service từ chối khởi động nếu token thiếu hoặc còn giá trị mẫu).

## Preview cho `/voices`

Lần đầu container khởi động, sidecar tạo sẵn clip mẫu cho **mọi giọng** và lưu vào
`$MODELS_DIR/previews/`. Nhờ vậy bấm nghe thử trong `/voices` chỉ đọc file WAV, không
phải chạy model.

- `TTS_PREWARM=block` (mặc định trong compose): tạo xong mới báo healthy → web chờ.
- `TTS_PREWARM=background`: tạo nền, web mở ngay.
- `TTS_PREWARM=off`: tắt.
- `TTS_PREVIEW_FORCE=1`: tạo lại toàn bộ dù file đã có.
- Câu mẫu phải khớp `DEFAULT_PREVIEW_TEXT` trong `lib/tts/catalog.ts`.
- `voice` nhận cả id lẫn tên hiển thị (`quangminh` hoặc `Quang Minh`).
- Dung lượng cache khoảng 17 MB cho 37 giọng.

Lần đầu (máy có GPU, gồm OmniVoice) mất khoảng 3–6 phút; các lần sau chỉ stat file
và khởi động trong vài giây.

## Capability (Agent Contract, `POST /v1/tasks`)

| Capability | Input | Output |
|---|---|---|
| `tools.tts.synthesize` | `{engine, voice?, text, align_text?, speed?, align?, output_file}` | `{file, engine, voice, sample_rate, duration_sec, alignment, aligner}` |
| `tools.tts.transcribe` | `{audio_file, language?}` | `{text, words, aligner, …}` |

Đường dẫn (`output_file`, `audio_file`) tính từ gốc `storage/` dùng chung; WAV được ghi thẳng vào đó
(không gửi audio base64 qua HTTP). Schema đầy đủ: `stensor_contracts.tools` hoặc `GET /manifest`.

`alignment` có dạng ElevenLabs:

```json
{
  "characters": ["T", "e", "a", "m", " ", "…"],
  "character_start_times_seconds": [0.0, 0.03, "…"],
  "character_end_times_seconds": [0.03, 0.07, "…"]
}
```

## Route truy vấn (đồng bộ, cần Bearer token)

| Method | Path | Mô tả |
|---|---|---|
| GET | `/health` | liveness (không cần token) |
| GET | `/manifest` | Agent Contract (không cần token) |
| GET | `/status` | engine + GPU + aligner |
| GET | `/engines` | catalog engine/giọng (dùng cho trang `/voices`) |
| GET | `/previews` | tiến độ clip mẫu đã tạo / còn thiếu |
| POST | `/preview` | `{engine, voice, text?, speed?}` → WAV (có cache) |
| POST | `/warmup` | nạp trước model của 1 engine |

`align_text` là câu hiển thị trên caption; `text` là câu đưa vào TTS (có thể đã
qua `TTS_OVERRIDES`). Aligner căn theo `align_text`, nên timestamp vẫn dùng được
dù đã thay cách đọc.

## Aligner

- `faster-whisper small` int8, chạy **CPU** để nhường VRAM cho OmniVoice.
  `small` nhanh hơn `large-v3` ~3×; đổi `WHISPER_MODEL=large-v3` nếu cần timestamp
  chính xác hơn (chậm hơn trên CPU).
- ASR word timestamps → `difflib` khớp về token của caption → nội suy chỗ thiếu.
- Nếu coverage thấp hoặc aligner tắt (`TTS_ALIGN=0`), trả về ước lượng theo độ
  dài (pipeline đã có fallback tương tự).

## Biến môi trường

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `TTS_ENGINES` | `vieneu,zerotts,omnivoice` | engine bật |
| `TTS_PREWARM` | `background` (compose: `block`) | `block` / `background` / `off` |
| `TTS_PREVIEW_FORCE` | `0` | `1` để tạo lại toàn bộ clip mẫu |
| `MODELS_DIR` | `/models` | nơi chứa weights + preview cache |
| `HF_HOME` | `/models/hf` | cache Hugging Face |
| `TTS_ALIGN` | `1` | `0` để tắt aligner |
| `WHISPER_MODEL` | `small` | model aligner (`large-v3` nếu cần chính xác hơn) |
| `WHISPER_DEVICE` | `cuda` (compose; `cpu` trong `docker-compose.cpu.yml`) | aligner chạy GPU, tốn ~2GB VRAM |
| `WHISPER_COMPUTE` | `float16` (`int8` khi CPU) | compute type của aligner |
| `VIENEU_PRECISION` | _(fp32)_ | `int8` nếu CPU có VNNI |
| `ZEROTTS_MODEL` | `zeroweight-ai/ZeroTTS` | repo weights |
| `OMNIVOICE_MODEL` | `k2-fsa/OmniVoice` | có thể trỏ vào fine-tune Việt |
| `OMNIVOICE_STEPS` | `32` | diffusion steps |
| `OMNIVOICE_ALLOW_CPU` | `0` | cho phép chạy CPU (rất chậm) |
| `OMNIVOICE_COMMERCIAL_ACK` | `0` | xác nhận đã đọc license CC-BY-NC |

## Giọng OmniVoice

OmniVoice không có preset giọng. 6 giọng trong `app/engines/omnivoice_engine.py`
được **voice design** một lần rồi **đóng băng** thành file WAV + transcript trong
`$MODELS_DIR/omnivoice/voices/` (hoặc `assets/omnivoice/` nếu bạn tự chuẩn bị).
Lần tổng hợp đầu tiên sẽ tạo clip mẫu; các lần sau dùng `VoiceClonePrompt` đã
cache nên giọng không đổi.

Muốn dùng giọng riêng: đặt `assets/omnivoice/<id>.wav` + `<id>.txt` rồi khai báo
`id` trong `PRESETS`.

## Hiệu năng (đo trên RTX 3060 12GB + Docker Desktop)

Một câu ~5 giây audio, đã gồm aligner `small`:

| Engine | Cold start | Warm | TTS-only RTF |
|---|---|---|---|
| VieNeu v3 Turbo (CPU ONNX) | ~18s | ~4.8s | 0.88 |
| ZeroTTS (CPU ONNX) | ~12s | ~5.5s | 0.82 |
| OmniVoice (GPU fp16) | ~2 phút (nạp model + Triton compile) | ~3.5s | 0.42 |

Cold start chỉ trả một lần cho mỗi engine sau khi container khởi động. Video 8 chương
(~64s audio) đã render end-to-end thành công với VieNeu, alignment đủ 8/8 chương.
Số đo mang tính tham khảo — CPU/GPU khác sẽ cho kết quả khác.

## Test

Test chạy trong image (cần build trước), từ thư mục gốc repo:

```bash
make test-tts
```
