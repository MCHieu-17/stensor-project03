.PHONY: clean-cache db contracts setup dev up down test lint migrate import-legacy

setup:            ## cài dependency Python + Node
	uv sync --all-packages
	npm install --no-audit --no-fund

up:               ## chạy toàn bộ stack bằng Docker (CPU)
	docker compose up --build

up-gpu:           ## như trên, bật GPU cho TTS
	docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build

down:
	docker compose down

clean-cache:      ## xoá cache build Docker (ALL=1 để xoá hết)
	scripts/clean-build-cache.sh $(if $(ALL),--all)

db:               ## bật Postgres cho test + dev
	docker compose up -d postgres

test: db          ## pytest toàn workspace
	uv run --all-packages pytest packages -q
	for d in services/agents/marketing/*/; do (cd $$d && uv run --all-packages pytest -q || [ $$? -eq 5 ]) || exit 1; done
	cd apps/backend && uv run --all-packages pytest -q
	npm test --workspace @stensor/renderer   # RENDER_E2E=1 để render thật (cần Chrome)

lint:
	uv run ruff check .
	npm run typecheck --workspaces --if-present

migrate:
	cd apps/backend && uv run --all-packages python manage.py migrate

import-legacy:     ## nhập dữ liệu JSON cũ (data/) vào Postgres
	cd apps/backend && uv run --all-packages python manage.py import_legacy

contracts:        ## sinh JSON Schema + TS types từ pydantic contracts
	uv run --all-packages python scripts/gen_contracts.py
