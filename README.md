# Stensor Studio

Nền tảng "công ty ảo": web quản lý (Next.js) + control plane (Django) + các agent (FastAPI).
Phòng ban đầu tiên: Marketing (ý tưởng → research/kế hoạch → kịch bản → video).

```bash
cp .env.example .env     # điền giá trị
make setup               # uv + npm
make up                  # docker compose
make test
```

Cấu trúc: `apps/` (backend, web) · `services/` (agents, tools) · `packages/` (contracts, agent-kit) · `legacy/` (code cũ, sẽ xoá).
