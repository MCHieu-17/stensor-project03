# Stensor Studio

Nền tảng "công ty ảo": web quản lý (Next.js) + control plane (Django) + các agent/tool (FastAPI, Node).
Phòng ban đầu tiên: Marketing (ý tưởng → research/kế hoạch → kịch bản → video).

```bash
cp .env.example .env     # điền giá trị
make secrets             # in secret ngẫu nhiên → tự dán vào .env
make check-env           # báo biến bắt buộc còn thiếu (chỉ in tên, không in giá trị)
make setup               # uv + npm
make up                  # docker compose (kiểm tra .env trước)
make test                # pytest + test renderer (bật Postgres)
make help                # mọi lệnh
```

Lần đầu: `docker compose exec backend python manage.py createsuperuser`.

## Cấu trúc

| Thư mục | Vai trò |
|---|---|
| `apps/backend` | Django: API, auth, admin, registry agent, workflow engine, orchestrator, các phòng ban (`departments/<dept>`) |
| `apps/web` | Next.js: chỉ giao diện, gọi `/api/*` (rewrite sang Django) |
| `services/agents/<dept>/<agent>` | Agent FastAPI theo Agent Contract (dùng `packages/agent-kit`), package Python `<dept>_<agent>` |
| `services/tools/{renderer,tts}` | Tool dùng chung (render video, giọng đọc), cũng theo Agent Contract |
| `packages/contracts` | Schema pydantic: protocol chung ở gốc, payload từng phòng ban ở `stensor_contracts/<dept>` (+ TS types: `make contracts`) |
| `packages/agent-kit` | SDK dựng agent/tool: app factory, task runner, callback, `ToolClient`, LLM client |
| `storage/` | Dữ liệu runtime (video, audio, model, cache) — không commit |

Tài liệu kiến trúc nằm ở `docs/` và **chỉ có ở máy local** (không đưa lên git).

## Bảo mật giữa các service

- Mỗi service có **token riêng** (`PLANNER_TOKEN`, `PRODUCER_TOKEN`, `RENDERER_TOKEN`, `TTS_TOKEN`); không còn
  token dùng chung. Backend chỉ nhận callback của một task từ đúng agent sở hữu capability của task đó.
- `docker-compose.yml` chỉ chuyển cho mỗi container các biến nó cần (agent không thấy key của agent khác).
- Thiếu secret hoặc còn giá trị mẫu → service từ chối khởi động, kèm thông báo (không in giá trị).
- `make scan-secrets` quét toàn bộ lịch sử git bằng gitleaks; CI chạy bước này trên mỗi push/PR.

## Phân quyền

Mỗi phòng ban có hai nhóm quyền: `dept:<slug>:member` (dùng API) và `dept:<slug>:reviewer` (thêm quyền duyệt:
chọn phương án, duyệt video, publish format). Superuser có mọi quyền.

```bash
docker compose exec backend python manage.py grant_role <username> marketing member     # hoặc reviewer
docker compose exec backend python manage.py grant_role <username> marketing member --revoke
```

## Video mẫu (format)

Chép video dọc 9:16 vào `storage/samples/`, rồi vào **/formats** bấm **Quét**. Hệ thống đọc metadata, transcript,
palette và frame; file gốc không bị sửa. Video không bao giờ được commit vào git.
