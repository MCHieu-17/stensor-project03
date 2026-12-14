# Hướng dẫn định dạng video — stensor explainer

Tài liệu này là **hợp đồng format** giữa Agent 01 (viết kịch bản), Agent 02 (thiết kế hình ảnh) và bộ component Remotion. Mọi video do hệ thống tạo ra phải tuân theo đây để cùng một "chất" với video mẫu `videos/template_video.mp4`.

Nguồn số liệu: đo trực tiếp từ video mẫu (ffprobe/OpenCV) + phân tích 12 frame trải đều 139 giây.

---

## 1. Thông số xuất bản

| Thuộc tính | Giá trị | Ghi chú |
|---|---|---|
| Khung hình | 1080 × 1920 (9:16) | dọc, TikTok / Reels / Shorts |
| FPS | 30 | cố định |
| Thời lượng | 85–160 giây | mẫu: 139 giây |
| Video codec | H.264, CRF 20, preset medium | `pixelFormat` mặc định yuv420p |
| Audio | AAC 192 kbps, 48 kHz | giọng đọc + nhạc nền (nếu có) |
| Số chương | 8 | mẫu: 8 chương, 11–24 giây/chương |
| Ngôn ngữ | tiếng Việt, giữ thuật ngữ tiếng Anh | không dịch máy móc |

## 2. Bảng màu

| Token | Mã | Dùng cho |
|---|---|---|
| `cream` | `#F2EDE1` | nền toàn khung |
| `paper` | `#FDFCF5` | mặt card |
| `navy` | `#10203A` | chữ, viền, pill, thanh tiến trình |
| `coral` | `#F55B2D` | nhấn chính, số liệu, gạch caption, CTA |
| `yellow` | `#FAD13E` | highlight caption, card được chọn |
| `blue` | `#2F6EBF` | minh họa, badge phụ |
| `sky` | `#CEE2FD` | nền minh họa |
| `periwinkle` | `#8DA0CD` | khối minh họa phụ |
| `teal` | `#0E9C7C` | "đúng / làm được / thành công" |
| `red` | `#E03B2F` | "sai / giới hạn" |
| `muted` | `#7E7D82` | chú thích, nhãn phụ |

Không dùng gradient màu mạnh, không dùng ảnh thật, không dùng bóng mờ mềm. Card dùng **hard shadow** navy lệch 8px.

## 3. Typography

| Vai trò | Font | Cỡ / weight | Ghi chú |
|---|---|---|---|
| Caption | Be Vietnam Pro | 60→54→48→44→40→36, weight 800 | tự co theo độ dài, line-height 1.24 |
| Tiêu đề card | Be Vietnam Pro | 58–68, weight 800 | letter-spacing âm nhẹ |
| Body | Be Vietnam Pro | 26–34, weight 600 | |
| Nhãn chương | IBM Plex Mono | 30, weight 500 | IN HOA, letter-spacing 0.07em |
| Credit nguồn | IBM Plex Mono | 22, weight 400 | IN HOA, opacity 0.62 |
| Wordmark | Poppins | 42, weight 600 | letter-spacing -0.025em |

Font được nhúng từ `public/fonts/` và nạp bằng `FontFace` + `delayRender` trước frame đầu tiên, nên render không phụ thuộc mạng.

## 4. Bố cục (px trên khung 1080×1920)

| Vùng | Toạ độ | Ghi chú |
|---|---|---|
| Lề an toàn | 64 | trái/phải |
| Header pill + nhãn chương | top 70, cao 56 | pill `01 / 08` + tên chương |
| Thanh tiến trình | top 148, cao 18 | chia đúng bằng số chương, gap 10 |
| Vùng nội dung | top 216 → 1216 | card/minh họa |
| Khối caption | top 1286, rộng 952, cao tối đa 302 | gạch coral 6px + chữ |
| Credit nguồn | đáy 58, trái 64 | chỉ hiện khi chương có `source` |
| Wordmark | đáy 48, phải 64 | `stensor` |
| Góc ngoặc | inset 26 | 4 góc, nét 2px, opacity 0.45 |

Nền: kem + grid 60px (đậm hơn mỗi 5 ô = 300px) + lớp chấm li ti tạo cảm giác giấy.

## 5. Thành phần khung

### Header chương
- Pill navy bo tròn 14px, chứa `01` màu trắng + `/ 08` mờ 55%.
- Tên chương IN HOA bằng mono, cùng hàng, cách pill 22px.
- Tối đa 24 ký tự.

### Thanh tiến trình
- Đúng bằng số chương, mỗi đoạn rộng `(952 − 10×(n−1))/n`.
- Chương đã qua: tô coral 100%. Chương hiện tại: tô dần theo thời gian thực của chương. Chương sau: rỗng, viền navy.

### Caption
- Caption **chính là lời thoại** của chương (không viết lại), nên luôn khớp với giọng đọc.
- Hiển thị nguyên văn, tối đa 260 ký tự/chương (luật v1); tự chọn cỡ chữ nhỏ nhất còn vừa 302px.
- 1–3 cụm được highlight mỗi chương; highlight phải là **chuỗi con chính xác** của caption.
- Highlight là nền vàng bo 7px, tô từ trái sang phải bắt đầu đúng thời điểm cụm từ được đọc (dùng alignment ký tự của TTS sidecar).
- Gạch coral dọc cao bằng khối chữ, cách chữ 40px.
- Không dùng dấu ngoặc kép bao quanh caption, không emoji.

### Credit nguồn
- Chỉ xuất hiện khi chương trích số liệu: `NGUỒN: <tên>, <năm>`.
- Tối đa 64 ký tự, IN HOA, mono, opacity thấp.

## 6. Bộ layout (13 block cố định)

Agent 02 chỉ được chọn trong danh sách này. Mô tả đầy đủ + ví dụ JSON nằm trong `src/agents/catalog.ts` (được nhúng vào prompt).

| Layout | Dùng khi | Trường chính |
|---|---|---|
| `hookAnalogy` | mở bài bằng ví dụ đời thường | `badge?`, `payoff`, `illustration`, `sideNote?`, `supportingText?` |
| `definitionCard` | định nghĩa một khái niệm | `icon`, `term`, `subtitle`, `chips?` |
| `flowDiagram` | cơ chế 2 bước trước→sau | `leftLabel`, `rightLabel`, 2 illustration, `arrowLabel?` |
| `promptWorld` | prompt biến thành thế giới | `badge?`, `prompt`, `illustration`, `note?` |
| `statHero` | một con số gây ấn tượng | `value`, `unit`, `label`, `note?` |
| `countGrid` | trực quan hoá số lượng | `value`, `label`, `total`, `filled` |
| `capabilityMeter` | tỉ lệ / mức thành công | `value`, `unit`, `label`, `percent`, `note?` |
| `timeline` | tiến hoá theo mốc thời gian | 2–4 × `{year,label}` |
| `comparisonSplit` | đối chiếu có/không | `leftTitle`, `rightTitle`, 1–2 item mỗi bên, `leftTone` |
| `quizCards` | câu hỏi tương tác | `question`, 2–3 × `{label,illustration,highlight}` |
| `ctaCard` | kêu gọi bình luận/theo dõi | `title`, `action`, `subtitle`, `illustration` |
| `bulletIcons` | 2–3 ý quan trọng | `title?`, 2–3 × `{icon,title,text?}` |
| `heroCard` | một ý lớn cần nhấn | `badge?`, `title`, `subtitle`, `illustration`, `footnote?` |

Quy tắc nhịp hình ảnh:
- Chương 1 dùng `hookAnalogy` / `heroCard` / `promptWorld`.
- Chương cuối dùng `ctaCard` / `quizCards`.
- Không lặp cùng layout ở hai chương liền nhau; mỗi layout tối đa 2 lần; tối thiểu 5 layout khác nhau/video.
- Chữ trên hình ngắn (theo `max` trong schema), không nhồi 2 ý vào 1 card.

## 7. Minh họa

- Vector phẳng, viền navy 5px, nét bo tròn, không gradient, không đổ bóng mềm.
- Chỉ dùng các màu trong palette, diện tích lớn là paper/sky, điểm nhấn coral/yellow.
- Bộ 26 hình dựng sẵn trong `remotion/illustrations/`: `person`, `person-thinking`, `robot-arm`, `car`, `gamepad`, `phone`, `globe`, `chip`, `lock`, `chat`, `comment`, `cloud`, `clock`, `mountain`, `sun`, `tree`, `ball-fall`, `database`, `document`, `play`, `spark`, `world-grid`, `cube`, `graph`, `check`, `cross`.
- Hình là component SVG, animate được (scale/spring/stagger), không phải ảnh raster.

## 8. Chuyển động

- Cắt cứng giữa các chương (không wipe, không fade đen).
- Phần tử vào bằng spring nhẹ: `damping 18`, `stiffness 130`, dịch lên 26–28px, stagger 5–7 frame.
- Số liệu đếm tăng trong ~24–30 frame.
- Prompt trong `promptWorld` hiện như đang gõ (2,2 ký tự/frame) + caret nhấp nháy 15 frame.
- Thanh đo/lưới ô/đường timeline lớn dần theo frame.
- Không dùng parallax, zoom ảnh, hiệu ứng 3D, glitch.
- Caption vào sau khi chương bắt đầu ~3 frame; highlight tô trong 9 frame kể từ lúc từ đầu tiên được đọc.

## 9. Cấu trúc kể chuyện 8 nhịp

Rút từ video mẫu (world model):

1. **GIỚI THIỆU** — hook bằng tình huống quen thuộc: quả bóng rơi, "mô hình thế giới thu nhỏ".
2. **ĐỊNH NGHĨA** — một câu, kèm sơ đồ tối giản (tình huống → dự đoán).
3. **GỐC RỄ** — mốc thời gian, bối cảnh, con số gây ấn tượng (867 tham số, 2018).
4. **SẢN PHẨM** — ví dụ cụ thể, prompt → thế giới, thông số.
5. **BẰNG CHỨNG** — thí nghiệm, số liệu, tỉ lệ thành công (62 giờ dữ liệu, 65–80%).
6. **NGƯỜI CHƠI LỚN** — ai khác đang làm (NVIDIA Cosmos, nền tảng mở).
7. **GIỚI HẠN** — điều chưa làm được, cảnh báo (vài phút, trôi dần).
8. **KẾT** — chốt ý + câu hỏi tương tác + follow.

Agent 01 luôn viết đúng 8 chương, giữ đủ: hook → định nghĩa → bằng chứng → giới hạn → CTA.
Mỗi chương là câu hoàn chỉnh, kết thúc bằng dấu câu; **không dùng dấu ba chấm** và không bỏ lửng câu.
Nếu chương vượt ngân sách, hệ thống viết lại nguyên câu; không cắt bớt chữ để tránh TTS đọc dở.
Mỗi chương 28–45 từ (đích 32–36) để video luôn dưới 160 giây và caption trên hình không quá 260 ký tự. Giới hạn thật lấy từ luật format đang pin cho dự án.

## 10. Giọng đọc & âm thanh

- Mặc định dùng **TTS mã nguồn mở chạy local** (`services/tts`): VieNeu-TTS v3 Turbo,
  ZeroTTS hoặc OmniVoice. Chọn engine + giọng tại `/voices`; mỗi video lưu lại giọng
  tại lúc sinh nên retry không bị đổi.
- Fallback: đặt `TTS_PROVIDER=elevenlabs` để dùng lại `eleven_v3`
  (`eleven_multilingual_v2` **không** hỗ trợ tiếng Việt). `eleven_v3` không hỗ trợ
  `previous_text`/`next_text`; app tự bỏ qua và các chương vẫn nối bằng nội dung.
- Tốc độ mục tiêu ~147 từ/phút; mỗi chương 28–45 từ (chương cuối tối thiểu 10).
  Video 8 chương ≈ 224–360 từ ≈ 91–147 giây, luôn dưới 160 giây.
- Số trong lời thoại viết bằng chữ ("năm mươi ba giờ", "năm 2018"); thuật ngữ tiếng Anh
  giữ nguyên — các engine local đọc từ tiếng Anh chen trong câu tiếng Việt nhờ G2P
  song ngữ.
- Nếu một từ bị đọc sai, thêm cặp thay thế vào `TTS_OVERRIDES` (chỉ ảnh hưởng TTS,
  không đổi chữ trên hình). Aligner căn theo caption gốc nên highlight vẫn chạy đúng.
- Alignment ký tự do sidecar trả về (`/tts-with-timestamps`, cùng shape với
  ElevenLabs `/with-timestamps`): forced alignment bằng `faster-whisper` rồi bung
  word → char. Nếu aligner tắt hoặc coverage thấp, hệ thống ước lượng theo độ dài từ.
- Nhạc nền: một track cố định (`BGM_PATH`), loop toàn video, volume 0.09, fade in 24
  frame / fade out 48 frame. Voice luôn ở mức 1.0.

## 11. Giới hạn kỹ thuật (luật v1 trong `content/formats/v1.json`)

| Giới hạn | Giá trị |
|---|---|
| Số chương | 8 |
| Từ mỗi chương | 28–45 (chương cuối ≥ 10) |
| Tổng từ | 224–360 |
| Ký tự caption trên hình | ≤ 260 |
| Caption đăng bài | ≤ 45 từ / ≤ 320 ký tự |
| Nhãn chương | ≤ 24 ký tự |
| Highlight | 1–3 cụm, mỗi cụm 2–44 ký tự, phải là substring của caption |
| Credit nguồn | ≤ 64 ký tự |
| Thời lượng dự kiến | 85–160 giây (tính từ tổng từ, 2,45 từ/giây) |

Các giới hạn này được kiểm tra **trước khi render** (`src/video/lint.ts`).
`src/video/normalize.ts` chỉ bỏ **nguyên câu** ở cuối chương và rút caption đăng bài; narration quá dài
được agent viết lại trong ngân sách, không bao giờ bị cắt giữa câu. Nếu không viết lại được, phương án
đó bị loại để tránh TTS đọc một câu dở dang.
Sau khi TTS, nếu tổng thời lượng thật ≥ 160 giây, video bị chặn trước khi render.

## 12. Checklist QA

Trước khi render:
- [ ] Đúng 8 chương, mỗi chương 28–45 từ và ≤ 260 ký tự.
- [ ] Tổng 224–360 từ; video ước tính < 160 giây.
- [ ] Caption đăng bài ≤ 45 từ, 1–2 câu, không hashtag trong caption.
- [ ] Không bịa số liệu; nếu có research, chương có số liệu phải có `source` nằm trong danh sách nguồn đã tìm.
- [ ] Nếu dự án không dùng research, không hiển thị `source` để tránh nguồn giả.
- [ ] 5+ layout khác nhau, không lặp liền kề.
- [ ] Highlight khớp từng dấu với caption.

Sau khi render:
- [ ] 3 still QA không tràn chữ, không đè wordmark.
- [ ] Caption khớp tiếng (highlight sáng đúng lúc).
- [ ] Tổng thời lượng 85–160 giây.
- [ ] Có tiếng ở mọi chương; không có khoảng lặng bất thường.
- [ ] SRT tải được và đúng timing.

## 13. Muốn đổi format thì làm ở đâu?

### Đổi luật nội dung/nhịp/cấu trúc/palette (không cần code)

1. Vào `/formats`, thêm video mẫu hoặc bấm **Quét thư mục videos**.
2. Nhập yêu cầu và bấm **Nhờ trợ lý chốt format**.
3. Xem bản nháp + diff, bấm **Áp dụng** để tạo `content/formats/vN.json`.
4. Dự án mới dùng luật mới; dự án cũ giữ version cũ.

CLI tương đương:

```bash
npm run format:list
npm run format:analyze -- videos/template_video.mp4
npm run format:draft -- "nhịp nhanh hơn, caption ngắn hơn"
npm run format:publish -- <draftId>
npm run format:check
```

### Đổi cấu trúc dựng hình (cần code)

1. `content/render/v1.json` — canvas, typography, toạ độ, scene prop limits. Đây là hợp đồng với component.
2. `remotion/theme.ts` + `remotion/components/` — khung, header, caption; palette nhận qua CSS variables.
3. `remotion/blocks/layouts.tsx` — 13 layout.
4. `remotion/illustrations/` — bộ minh họa.
5. `src/agents/catalog.ts` — mô tả layout cho Agent 02 (phải khớp component).
6. `src/agents/prompts.ts` — prompt dựng từ luật format.
7. `src/video/lint.ts` / `src/video/spec.ts` — luật kiểm tra.

Nếu thay đổi renderer làm video khác đi rõ rệt, tăng `renderSpecVersion` và ghi lại trong tài liệu này. Agent 03 không được tự đổi các file trên.

## 14. Đầu ra khi duyệt

```
output/accepted/<YYYY-MM-DD>_<slug>-<suffix>/
├─ video.mp4          # 1080×1920, H.264 + AAC
├─ thumbnail.jpg      # frame QA đầu tiên
├─ subtitles.srt      # sinh từ alignment
├─ caption.md         # nền tảng, hook, caption, hashtag, dàn ý
├─ description.txt    # caption + hashtag để dán khi đăng
└─ metadata.json      # idea, plan snapshot, video spec, voice, audio, review, format version + profile
```

`metadata.json` đủ để tái lập video: giữ nguyên spec, voice ID, model, settings và đường dẫn audio đã cache.
