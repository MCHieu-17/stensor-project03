# Giọng OmniVoice đóng gói sẵn

Thư mục này cho phép ship sẵn clip mẫu cho engine OmniVoice thay vì để sidecar
tự sinh bằng voice design ở lần chạy đầu.

Quy ước: mỗi giọng cần 2 file cùng tên

```
<id>.wav   # 3–10 giây, mono, 24 kHz, giọng nói rõ, không nhạc nền
<id>.txt   # transcript chính xác của clip
```

`<id>` phải khớp với `id` trong `app/engines/omnivoice_engine.py` (ví dụ
`nu-bac-tin-tuc`). Nếu thiếu file, sidecar sẽ tự tạo clip bằng voice design rồi
lưu vào `$MODELS_DIR/omnivoice/voices/`.

Chỉ dùng clip bạn có quyền sử dụng. OmniVoice weights là CC-BY-NC — xem
`../../README.md`.
