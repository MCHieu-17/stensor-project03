# Stensor Studio

Nền tảng "công ty ảo": web quản lý (Next.js) + control plane (Django) + các agent/tool (FastAPI, Node).
Phòng ban đầu tiên: Marketing (ý tưởng → research/kế hoạch → kịch bản → video).

```bash
cp .env.example .env     # điền giá trị
make setup               # uv + npm
make up                  # docker compose
make test
make help                # mọi lệnh
```

## Cấu trúc

| Thư mục | Vai trò |
|---|---|
| `apps/backend` | Django: API, auth, admin, registry agent, workflow engine, orchestrator, các phòng ban (`departments/<dept>`) |
| `apps/web` | Next.js: chỉ giao diện, gọi `/api/*` (rewrite sang Django) |
| `services/agents/<dept>/<agent>` | Agent FastAPI theo Agent Contract (dùng `packages/agent-kit`) |
| `services/tools/{renderer,tts}` | Tool dùng chung (render video, giọng đọc) |
| `packages/contracts` | Schema pydantic dùng chung + TS types sinh ra (`make contracts`) |
| `packages/agent-kit` | SDK dựng agent: app factory, task runner, callback, LLM client |
| `storage/` | Dữ liệu runtime (video, audio, model, cache) — không commit |

Tài liệu kiến trúc nằm ở `docs/` và **chỉ có ở máy local** (không đưa lên git).

## Video mẫu (format)

Chép video dọc 9:16 vào `storage/samples/`, rồi vào **/formats** bấm **Quét**. Hệ thống đọc metadata, transcript,
palette và frame; file gốc không bị sửa. Video không bao giờ được commit vào git.
