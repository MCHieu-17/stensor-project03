# stensor studio — Video automation

Từ **một ý tưởng** → **3 phương án** → **video dọc hoàn chỉnh** → **duyệt** → `output/accepted/`.

Hệ thống gồm 3 bước agent và một orchestrator tất định:

```
Ý tưởng
  └─▶ Agent 00 (LLM)  : quyết định + tìm nguồn web (tuỳ chọn)
        └─▶ Agent 01 (LLM)  : 3 phương án caption + dàn ý 8 chương (28–45 từ/chương)
        └─▶ Bạn chọn 1..3 phương án (không chọn ⇒ bắt buộc feedback ⇒ replan)
              └─▶ Agent 02 (LLM) : chọn layout + minh họa cho từng chương
                    └─▶ TTS local   : VieNeu / ZeroTTS / OmniVoice + alignment từng ký tự
                          └─▶ Remotion : render 1080×1920, caption highlight theo nhịp đọc
                                └─▶ Bạn duyệt (Duyệt / Sửa nhanh / Replan)
                                      └─▶ output/accepted/<ngày>_<slug>/
```

Video tuân theo **luật format có version** trong `content/formats/`. Luật này được tạo từ
video mẫu trong `videos/` và do Agent 03 đề xuất, con người duyệt trước khi áp dụng. Xem
[`docs/video-format-guide.md`](docs/video-format-guide.md). Thông số renderer cố định nằm ở
`content/render/v1.json`.

---

## 1. Yêu cầu

- Node.js ≥ 20 (đã test với Node 24) — **hoặc** chỉ cần Docker Desktop nếu chạy bằng `docker compose`
- Windows / macOS / Linux
- FFmpeg **không cần cài** — Remotion dùng binary đóng gói sẵn
- Docker ≥ 24 (khuyến nghị) cho service TTS local; hoặc Python 3.11 nếu chạy sidecar trực tiếp
- Một endpoint LLM tương thích OpenAI (OpenAI, OpenRouter, DeepSeek, proxy nội bộ…)
- GPU NVIDIA ≥ 8GB là tuỳ chọn — chỉ cần cho engine OmniVoice

## 2. Cài đặt

```bash
npm install
cp .env.example .env.local     # Windows: copy .env.example .env.local
npm run setup:browser          # tải Chrome headless cho Remotion (chỉ lần đầu)

# TTS mã nguồn mở chạy local (Docker):
npm run tts:models             # tải weights (~10 GB, chỉ lần đầu)
npm run tts:serve              # sidecar ở 127.0.0.1:8100
```

Điền `.env.local`:

```dotenv
OPENAI_API_KEY=sk-...
OPENAI_BASE_URL=https://api.river.ai/v1
OPENAI_MODEL=deepseek-ai/DeepSeek-V4.1-Flash-1017
OPENAI_JSON_MODE=json_object      # json_object | none

TAVILY_API_KEY=tvly-...           # tuỳ chọn: bật tìm thông tin web cho Agent 00
RESEARCH_MODE=auto                # auto | off | required

TTS_PROVIDER=local                # local | elevenlabs (fallback)
TTS_ENGINE=vieneu                 # vieneu | zerotts | omnivoice
TTS_VOICE=Mai Anh                 # chọn tại /voices
TTS_PREWARM=block                 # block | background | off
LOCAL_TTS_URL=http://127.0.0.1:8100
WHISPER_MODEL=small               # large-v3 nếu cần timestamp chính xác hơn

BGM_PATH=                         # tuỳ chọn: đường dẫn file nhạc bạn có bản quyền
BGM_VOLUME=0.09

PLAN_CONCURRENCY=2                # số plan chạy song song
POST_CONCURRENCY=2                # số video sản xuất song song
SAMPLE_CONCURRENCY=1              # số video mẫu phân tích song song
FORMAT_CONCURRENCY=1              # số bản nháp format chạy song song
RENDER_BUDGET=6                   # tổng frame-worker chia cho các video đang render
RENDER_CONCURRENCY=4              # mức tối đa mỗi video
WORKER_SHUTDOWN_WAIT_MS=15000
FORMAT_VISION=auto                # auto | off
SAMPLE_MAX_MB=300
MEDIA_PORT=3987
MOCK_AGENTS=0
MOCK_TTS=0
```

## 3. Chạy

```bash
npm run dev
```

Lệnh này chạy song song:

- **web** — Next.js tại `http://localhost:3000`
- **worker** — tiến trình nền xử lý plan / TTS / render, ghi trạng thái vào `data/`

Nếu chỉ muốn chạy riêng: `npm run dev:web` và `npm run dev:worker`.

### Chạy bằng Docker Compose (khuyến nghị khi bàn giao)

Yêu cầu: Docker Desktop (Windows/macOS) hoặc Docker Engine + Compose v2 trên Linux.

```bash
cp .env.example .env        # Windows: copy .env.example .env
# điền OPENAI_* và (tuỳ chọn) TTS_*

npm run docker:up           # có GPU NVIDIA (OmniVoice); = compose + docker-compose.gpu.yml
# npm run docker:up:cpu     # máy không GPU: chỉ VieNeu/ZeroTTS, bỏ torch
```

Mở `http://localhost:3000`. Ba service:

| Service | Việc |
|---|---|
| `web` | Next.js UI + API, cổng 3000 |
| `worker` | Agent 00/01/02/03, gọi TTS, Remotion render, media server nội bộ 3987 |
| `tts` | Sidecar Python: VieNeu + ZeroTTS + OmniVoice + aligner/transcribe, cổng nội bộ 8000 |

Dữ liệu nằm trên máy host:

```
./data                     trạng thái project, cache TTS, mẫu đã phân tích
./data/cache/research      cache kết quả web + usage credit theo ngày
./data/projects/<id>/research  brief + nguồn của từng lượt lên kế hoạch
./data/samples             frame/transcript/palette của video mẫu
./data/models/tts          weights của 3 engine TTS (~10 GB sau khi tải)
./content/formats          luật format đã publish (v1.json, v2.json…, index.json)
./content/render           thông số renderer cố định (canvas, typography, layout)
./videos                   video mẫu (được mount vào web/worker)
./output/accepted          video đã duyệt (video.mp4, caption.md, SRT, metadata…)
./assets                   nhạc nền read-only (đặt file vào đây: assets/bgm.mp3)
```

Tải trước weights để lần render đầu không phải chờ:

```bash
npm run tts:models
```

**Lần đầu chạy `docker compose up`**, sidecar sẽ tạo sẵn toàn bộ clip nghe thử cho trang
`/voices` (37 giọng) trước khi báo healthy. Web/worker chờ bước này, nên lần đầu lâu hơn
khoảng 3–6 phút tuỳ máy; các lần sau dùng lại cache trong `./data/models/tts/previews` và
gần như tức thì. Muốn bỏ qua bước tạo sẵn, đặt `TTS_PREWARM=off` trong `.env`.

Lệnh hữu ích:

```bash
npm run docker:up -- -d          # chạy nền (kèm GPU cho OmniVoice)
docker compose logs -f worker    # xem log agent / render
docker compose down              # dừng
docker compose build --no-cache  # build lại hoàn toàn
```

Nếu đã lỡ chạy `docker compose up` (không kèm overlay GPU), container `tts` sẽ mất GPU;
chạy lại `npm run docker:up -- -d` để bật lại.

Lưu ý khi dùng Docker:

- Image app đã gồm Chrome Headless Shell + font + thư viện hệ thống; **không cần cài FFmpeg/Chrome trên máy** và không cần chạy `npm run setup:browser`.
- Image TTS (`stensor-tts`) nặng ~8GB vì có PyTorch CUDA cho OmniVoice. Máy không có GPU:
  đặt `INSTALL_OMNIVOICE=0` trong `.env` để bỏ torch và chỉ dùng VieNeu/ZeroTTS.
- Lần đầu chạy `npm run tts:models` tải ~10GB weights vào `./data/models/tts`.
- Worker được cấp `shm_size: 4gb` cho Chromium vì có thể dựng 2 video cùng lúc. Nên cấp Docker ≥ 8GB RAM (thêm ~6GB nếu chạy OmniVoice).
- Worker chạy song song mặc định **2 video** (`POST_CONCURRENCY=2`) và **2 plan**. `RENDER_BUDGET=6` chia frame-worker cho các video đang render. Máy yếu giảm `POST_CONCURRENCY=1` hoặc `RENDER_BUDGET=4`.
- Docker dùng file **`.env`**; chạy local dùng `.env.local` (hoặc `.env`). Đừng commit các file này.
- `MEDIA_PORT=3987` là cổng nội bộ giữa worker và Chrome, **không cần** mở ra host.
- Cổng 3000 chưa có đăng nhập — chỉ mở trong mạng nội bộ, không expose trực tiếp ra internet.
- Trên Windows nên dùng WSL2 backend của Docker Desktop để render ổn định.

Xem layout của video trong Remotion Studio:

```bash
npm run studio        # mở remotion/index.ts
```

Chạy thử toàn bộ đường hình (không cần API key) và xuất still QA:

```bash
npm run render:demo -- "world model"
npm run render:demo -- "world model" --video   # render cả mp4 demo
```

## 4. Giọng đọc (mã nguồn mở)

Mở `http://localhost:3000/voices` để nghe thử và chọn giọng mặc định.

| Engine | License | Giọng | Thiết bị |
|---|---|---|---|
| VieNeu-TTS v3 Turbo | Apache-2.0 | 23 preset 3 miền | CPU |
| ZeroTTS | MIT | 8 preset | CPU |
| OmniVoice | **CC-BY-NC** (weights) | 6 giọng thiết kế | GPU |

- Chọn engine + giọng ở `/voices`; lựa chọn lưu vào `data/settings.json`.
- Mỗi post lưu một **snapshot** giọng tại lúc sinh → retry/quick-fix không bị đổi giọng.
- Từ nào bị đọc sai, thêm vào `TTS_OVERRIDES`, ví dụ
  `TTS_OVERRIDES=Genie=Jeanie;Cosmos=Cốt-mốt` (chỉ thay cho TTS, chữ trên hình giữ nguyên).
  Aligner căn theo caption gốc nên highlight vẫn đúng.
- Cache audio theo hash nội dung: sửa hình hoặc render lại **không phải sinh lại** chương không đổi.
- Fallback ElevenLabs: đặt `TTS_PROVIDER=elevenlabs` + `ELEVENLABS_API_KEY` / `ELEVENLABS_VOICE_ID`.
- Chi tiết sidecar: [`services/tts/README.md`](services/tts/README.md).

## 5. Tìm thông tin web (tuỳ chọn)

Trước khi Agent 01 viết kịch bản, **Agent 00 — Research Editor** quyết định có cần tìm thông tin mới hay không. Agent không phải lúc nào cũng search: chủ đề khái niệm ổn định sẽ được bỏ qua, chủ đề thời sự/sản phẩm/số liệu sẽ được tìm.

Mỗi dự án có 3 chế độ:

| Chế độ | Việc |
|---|---|
| `auto` (mặc định) | Agent tự quyết định có tìm hay không |
| `always` | Luôn tìm ít nhất 1 truy vấn trước khi viết |
| `off` | Không tìm, viết từ kiến thức sẵn có |

Tavily là provider mặc định:

```dotenv
SEARCH_PROVIDER=tavily
TAVILY_API_KEY=tvly-...
TAVILY_SEARCH_DEPTH=basic          # 1 credit/truy vấn; advanced = 2
RESEARCH_MODE=auto                 # auto | off | required
RESEARCH_MAX_SEARCHES=3            # tối đa 3 truy vấn/lượt (hard cap 4)
RESEARCH_DAILY_CREDIT_LIMIT=25     # ~750 credit/tháng nếu dùng đều
RESEARCH_CACHE_TTL_HOURS=168
RESEARCH_NEWS_CACHE_TTL_HOURS=24
```

- Tavily free: 1.000 credit/tháng, không cần thẻ. Một dự án thường tốn 1–3 credit.
- Kết quả được cache trong `data/cache/research/`; tin thời sự dùng TTL 24 giờ.
- Nếu agent quyết định không tìm, hoặc bạn chọn `off`, **trường `source` bị bỏ** để tránh nguồn do model tự nghĩ ra.
- Nếu Tavily lỗi/hết quota, planning vẫn chạy tiếp; chỉ mất phần nguồn.
- Ý tưởng video được gửi tới Tavily khi bật tìm kiếm. Chọn `off` nếu không muốn gửi dữ liệu ra ngoài.

Kiểm tra nhanh:

```bash
npm run check:search -- "world model AI 2026"
npm run check:research                 # xem agent quyết định search/skip
npm run research:usage                 # credit đã dùng trong tháng/ngày
npm run check:plan -- "OpenClaw là gì" # chạy cả research + 3 phương án
npm run check:plan -- "World model là gì" --no-research
```

## 6. Chế độ MOCK

| Biến | Tác dụng |
|---|---|
| `MOCK_AGENTS=1` | Agent 01/02 trả dữ liệu giả, không gọi LLM |
| `MOCK_TTS=1` | Tạo file WAV im lặng thay vì gọi TTS |
| `MOCK_TTS_SECONDS=2` | (tuỳ chọn) rút mỗi chương còn 2 giây để test render nhanh |

Dùng để test UI/pipeline mà không tốn tiền. UI hiện banner cảnh báo khi mock đang bật.

## 7. Luồng sử dụng

1. **Nhập ý tưởng** ở trang chủ → Agent 01 trả 3 phương án.
2. **Duyệt kế hoạch**:
   - chọn 1–3 phương án → `Tạo N video`;
   - hoặc không chọn → **bắt buộc** nhập feedback → `Gửi feedback & lên lại`.
3. **Theo dõi sản xuất**: mỗi video đi qua `writing_spec → synthesizing → rendering`, có % tiến độ,
   nút huỷ và log.
4. **Duyệt video cuối**:
   - `Duyệt & lưu` → copy vào `output/accepted/`;
   - `Sửa nhanh` → Agent 02 làm lại hình, **giữ nguyên lời thoại** (TTS cache được tái sử dụng);
   - `Lên kế hoạch lại` → Agent 01 nhận feedback và tạo 3 phương án mới.
5. Video đã duyệt hiển thị trong mục `Đã lưu`, tải được video + SRT + caption.

## 8. Cấu trúc project

```
src/
├─ app/                     Next.js App Router (UI + API route handlers)
│  ├─ page.tsx              trang chủ: nhập ý tưởng + danh sách dự án
│  ├─ p/[id]/page.tsx       trang dự án (polling 1.5s)
│  ├─ formats/page.tsx      video mẫu + luật format
│  ├─ voices/page.tsx       nghe thử + chọn giọng đọc
│  └─ api/...               projects, plan, select, review, formats, media, voices
├─ components/              UI thuần (SiteHeader, IdeaForm, ProjectView, FormatsView…)
├─ core/                    store, types, settings, labels, util, apiError
├─ agents/                  Agent 01 planner, Agent 02 specWriter, Agent 03 format
├─ research/                Agent 00 + cache/nguồn/budget
│  └─ search/               Tavily client + interface provider
├─ format/                  profile schema/store, phân tích mẫu, vision, agent
├─ video/                   schema zod, lint, normalize, text, timing, build props
├─ media/                   TTS provider + cache, WAV im lặng, media server, SRT
├─ tts/                     catalog engine/giọng từ sidecar
├─ pipeline/                producer (orchestrator), publish (output/accepted)
├─ render/renderVideo.ts    bundle + selectComposition + renderMedia/renderStill
├─ llm/client.ts            OpenAI-compatible + JSON repair + logging (vision-ready)
└─ worker/                  scheduler (2 video song song) + media server 3987

remotion/
├─ index.ts, Root.tsx       composition "Explainer" (1080×1920, 30fps)
├─ Explainer.tsx            ghép scene + audio + BGM + palette CSS vars
├─ components/              background grid, header, caption, card, pill…
├─ blocks/layouts.tsx       13 layout scene
├─ illustrations/           26 minh họa SVG
└─ theme.ts                 palette mặc định + CSS variable tokens

content/
├─ formats/                 v1.json, v2.json…, index.json (luật đã publish)
└─ render/v1.json           canvas/typography/layout cố định của renderer

videos/                     video mẫu (được mount vào web/worker)
output/accepted/            video đã duyệt + metadata (gồm format version)
data/                       dữ liệu làm việc (gitignored)
services/tts/               sidecar Python: 3 engine + aligner + /transcribe
scripts/                    check:plan, check:tts, format:*, research:*
docs/                       video-format-guide.md, tài liệu vận hành
```

### Luật format hoạt động thế nào

1. Bạn thêm video vào `videos/` hoặc upload ở `/formats`.
2. Worker đọc metadata, transcript, palette, frame và ghi chú hình ảnh.
3. Bạn nhập yêu cầu, ví dụ “nhịp nhanh hơn, caption ngắn hơn”.
4. Agent 03 tạo **bản nháp luật mới** dựa trên mẫu + luật hiện tại.
5. Bạn xem diff, bấm **Áp dụng** → `content/formats/vN.json` được tạo.
6. Dự án mới pin version mới; dự án cũ giữ version cũ. Metadata video đã duyệt lưu cả profile để tái lập.

```bash
npm run format:list
npm run format:analyze -- videos/template_video.mp4
npm run format:draft -- "nhịp nhanh hơn, caption ngắn hơn"
npm run format:publish -- <draftId>
npm run format:check
```

## 9. API

| Method | Route | Việc |
|---|---|---|
| POST | `/api/projects` | tạo dự án từ ý tưởng |
| GET | `/api/projects` · `/api/projects/:id` | danh sách / chi tiết |
| GET | `/api/projects/:id/research?attemptId=...` | brief + nguồn của lượt lên kế hoạch |
| POST | `/api/projects/:id/plan` | lên kế hoạch lại (kèm feedback) |
| POST | `/api/projects/:id/select` | chọn phương án; rỗng ⇒ bắt buộc feedback |
| POST | `/api/projects/:id/posts/:postId/review` | duyệt / từ chối (quick_fix / replan) |
| POST | `/api/projects/:id/posts/:postId/retry` | thử lại video lỗi |
| POST | `/api/projects/:id/posts/:postId/cancel` | huỷ video đang chạy |
| GET | `/api/voices` | catalog engine/giọng + giọng đang chọn |
| POST | `/api/voices/select` | lưu giọng mặc định |
| GET | `/api/voices/preview?engine=&voice=` | stream WAV nghe thử (có cache) |
| GET | `/api/media?p=...` · `/api/media?a=...` | stream video/ảnh/SRT có Range |
| GET | `/api/formats` | luật đang dùng + lịch sử + mẫu + nháp |
| POST | `/api/formats/samples` | upload video mẫu (stream thẳng ra đĩa) |
| POST | `/api/formats/samples/scan` | quét thư mục `videos/` |
| GET/DELETE | `/api/formats/samples/:id` | chi tiết / xoá mẫu |
| GET | `/api/formats/samples/:id/frame/:index` | xem frame đã trích |
| POST | `/api/formats/drafts` | nhờ Agent 03 chốt format |
| GET/DELETE | `/api/formats/drafts/:id` | theo dõi / huỷ nháp |
| POST | `/api/formats/drafts/:id/publish` | áp dụng luật mới (tạo version) |
| GET | `/api/formats/versions` · `/:id` | lịch sử luật |

## 10. Sự cố thường gặp

| Hiện tượng | Nguyên nhân / cách sửa |
|---|---|
| Trang đứng ở “Đang chờ worker” | Worker chưa chạy. Chạy `npm run dev` (cả hai) hoặc `npm run dev:worker`. |
| `Port 3987 đang bị chiếm` | Một worker khác đang chạy. Tắt nó hoặc đổi `MEDIA_PORT`. |
| `Thiếu OPENAI_API_KEY` | Điền key vào `.env.local`, **khởi động lại worker**. |
| Không thấy nguồn tham khảo | Agent 00 quyết định chủ đề không cần search, hoặc dự án đang `off`. Xem nhật ký; chọn “Luôn tìm” khi tạo dự án mới. |
| Tavily 401 | `TAVILY_API_KEY` sai hoặc chưa khởi động lại worker. |
| Tavily 432/433 | Hết credit free trong kỳ. Chạy `npm run research:usage`, đợi kỳ mới hoặc nâng gói; pipeline vẫn viết kịch bản từ kiến thức sẵn có. |
| `check:research` báo 404 model | `OPENAI_BASE_URL`/`OPENAI_MODEL` không khớp. Với river.ai dùng đúng tiền tố `deepseek-ai/DeepSeek-V4.1-Flash-1017`. |
| `Không kết nối được TTS sidecar` | Chạy `npm run tts:serve` (hoặc `docker compose up -d tts`), rồi mở `/voices` bấm **Tải lại**. |
| Sidecar báo `Cần GPU NVIDIA` | Engine OmniVoice cần GPU ≥ 8GB. Đổi `TTS_ENGINE=vieneu` (hoặc `zerotts`) ở `/voices`, hoặc thêm GPU qua `npm run docker:gpu`. |
| `Không nhận được alignment` | Aligner chưa tải xong hoặc `TTS_ALIGN=0`. Xem `docker compose logs tts`; chạy `npm run tts:models` để tải trước `faster-whisper`. |
| `TTS local 409` | Engine/giọng không khả dụng (thiếu GPU, thiếu package). Mở `/voices` xem lý do ở badge đỏ. |
| `TTS local 502` | Engine lỗi khi tổng hợp. Xem log sidecar; thử engine khác ở `/voices`. |
| TTS chậm ở chương đầu | Model cold start (ONNX nạp ~10–20s, whisper tải weights lần đầu). Các chương sau nhanh hơn; chạy `npm run tts:models` để tránh tải trong lúc render. |
| `Thiếu ELEVENLABS_API_KEY` (chỉ khi fallback) | Đặt `TTS_PROVIDER=local`, hoặc điền key + `ELEVENLABS_VOICE_ID`; hoặc `MOCK_TTS=1` để test bằng audio im lặng. |
| ElevenLabs 401/402 | Key hết hạn hoặc hết credit (chỉ ảnh hưởng khi `TTS_PROVIDER=elevenlabs`). |
| ElevenLabs 402 `paid_plan_required` — “Free users cannot use library voices via the API” | Voice đang chọn thuộc Library/Professional. Tài khoản free chỉ dùng voice `premade` qua API. Đổi `ELEVENLABS_VOICE_ID` sang voice `premade` (xem `GET /v2/voices`) hoặc nâng gói ElevenLabs. |
| ElevenLabs 400 `previous_text or next_text is not supported with eleven_v3` | Đã sửa: app tự bỏ 2 trường này với `eleven_v3`. Rebuild image rồi bấm “Thử lại” cho post lỗi. |
| LLM `404 Model ... is not available` / `not found` | `OPENAI_MODEL` phải khớp đúng `id` trong `GET /v1/models` của provider. Với river.ai: `deepseek-ai/DeepSeek-V4.1-Flash-1017` (giữ nguyên tiền tố). Đừng đổi sang tên rút gọn nếu `/models` không liệt kê tên đó. |
| LLM `402 ... Pass allowance` | Tài khoản LLM đã hết hạn mức trong kỳ. Nạp thêm hoặc bật “keep working after allowance”; đây không phải lỗi code. |
| Kế hoạch báo “quá dài” / “caption tối đa” | Hệ thống **viết lại từng chương** trong ngân sách, không cắt câu. Nếu sau nhiều lần vẫn không đạt, phương án đó bị loại để tránh video lỗi; xem log `[agent01]`. |
| Câu bị cắt “...” trong video cũ | Luật mới chặn dấu ba chấm trước TTS. Video cũ đã render vẫn giữ nguyên; lên kế hoạch lại nếu muốn sửa. |
| Trang `/formats` báo “Chưa có mẫu sẵn sàng” | Video mẫu đang chờ worker đọc. Xem `docker compose logs -f worker`; nếu lỗi, bấm **Thử lại**. |
| Format agent không nhận ảnh | Đặt `FORMAT_VISION=off` để chỉ dùng metadata/transcript/palette; agent vẫn tạo được luật. |
| Muốn tắt gửi frame mẫu ra ngoài | `FORMAT_VISION=off`. Transcript và palette vẫn được phân tích cục bộ. |
| 2 video render chậm hoặc hết RAM | Giảm `POST_CONCURRENCY=1` hoặc `RENDER_BUDGET=4`; đảm bảo Docker có ≥8GB RAM. |
| Render rất chậm | Giảm `RENDER_CONCURRENCY` (máy yếu) hoặc tăng (máy khoẻ). Video 2 phút ≈ 1–3 phút render trên i5-12400F. |
| Font sai trong video | Kiểm tra `public/fonts/*.ttf` còn đủ 7 file; worker/media server phải chạy. |
| Worker restart giữa render | Job dở được đưa lại hàng đợi khi worker khởi động; nhấn “Thử lại” nếu cần. |
| JSON lỗi từ LLM | Client tự gọi sửa 1 lần và log vào `data/logs/`; nếu vẫn lỗi, đổi model hoặc bật `OPENAI_JSON_MODE=none`. |

Xem log:

- `data/logs/agent00-*.json`, `agent01-*.json`, `agent02-*.json`, `agent03-*.json` — prompt + response thô
- `data/projects/<id>/project.json` — toàn bộ trạng thái
- cửa sổ chạy `npm run dev` — log worker

Kiểm tra nhanh Agent 01 mà không tạo project:

```bash
npm run check:plan -- "ý tưởng video"
npm run check:tts
npm test
```

`check:plan` dùng cùng file `.env` với Docker. Muốn kiểm tra bằng `.env.local`:

```powershell
$env:ENV_FILE=".env.local"; npm run check:plan -- "ý tưởng video"
```

`check:tts` gọi thật 1 chương ~30 từ qua engine đang chọn và kiểm tra alignment khớp caption.
Thử engine/giọng khác mà không sửa `.env`:

```bash
npm run check:tts -- --engine zerotts --voice maichi
npm run check:tts -- --provider elevenlabs --voice Xb7hH8MSUJpSbSDYk0k2
```

## 11. Giới hạn đã biết

- Chỉ 9:16, tiếng Việt, chưa tự đăng lên TikTok/YouTube (mới xuất file + caption).
- Chưa có đăng nhập; dùng local, một người.
- Render chạy **2 video song song** trên một máy; chưa có distributed rendering.
- Agent 03 chỉ đổi được luật nội dung/nhịp/cấu trúc/palette/wordmark; layout và component Remotion mới vẫn cần code.
- Bộ minh họa là 26 hình dựng sẵn (đúng style nhưng không vô hạn như designer người).
- Nhạc nền cần file có bản quyền do bạn cung cấp.
- Ảnh/vector không do AI sinh; chữ trên hình do LLM chọn trong khuôn layout cố định.

## 12. Giấy phép & chi phí

- **Remotion**: miễn phí cho cá nhân và công ty ≤ 3 người. Vượt mức cần license thương mại
  (Remotion for Automators tính theo lượt render).
- **TTS local**: miễn phí license. Chi phí thực tế là điện + GPU (OmniVoice). VieNeu và
  ZeroTTS chạy CPU, audio được cache nên sửa hình không phải sinh lại.
- **ElevenLabs** (nếu bật fallback): tính theo credit. Một video ~2 phút tốn khoảng
  2.000–2.500 credit; audio được cache nên sửa hình không tốn lại.
- **OmniVoice**: weights **CC-BY-NC** — không dùng cho nội dung thương mại. VieNeu
  (Apache-2.0) và ZeroTTS (MIT) dùng thương mại được.
- **LLM**: vài cent/video với model tầm trung.
- **Tavily**: free 1.000 credit/tháng (basic search 1 credit/lượt). Một dự án thường 1–3 credit;
  vượt free tính khoảng $0.008/credit. Agent 00 chỉ tìm khi cần, nên phần lớn dự án không tốn credit.
