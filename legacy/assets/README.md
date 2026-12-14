# assets

Đặt **nhạc nền có bản quyền** ở đây, ví dụ:

```
assets/bgm.mp3
```

Trong `.env`:

```dotenv
BGM_PATH=assets/bgm.mp3
BGM_VOLUME=0.09
```

Khi chạy Docker, thư mục này được mount read-only vào container tại `/app/assets`.
Để trống nếu chưa có nhạc — video vẫn render bình thường, chỉ có voiceover.
