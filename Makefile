.PHONY: help check-env secrets scan-secrets clean-cache test-tts db contracts setup up up-cpu down test lint migrate import-legacy

# Postgres credentials etc. come from .env (read by uv, never echoed).
UV_RUN = uv run --all-packages $(if $(wildcard .env),--env-file $(CURDIR)/.env)

help:             ## liệt kê các lệnh
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | sed -E 's/:.*## /\t/' | column -t -s "$$(printf '\t')"


setup:            ## cài dependency Python + Node
	uv sync --all-packages
	npm install --no-audit --no-fund

check-env:        ## kiểm tra .env đủ secret (chỉ in tên biến thiếu)
	@scripts/check-env.sh

secrets:          ## in secret mới để dán vào .env
	@scripts/gen-secrets.sh

up: check-env     ## chạy toàn bộ stack bằng Docker (TTS dùng GPU NVIDIA)
	docker compose up --build

up-cpu: check-env ## như trên cho máy không có GPU (TTS + aligner chạy CPU)
	docker compose -f docker-compose.yml -f docker-compose.cpu.yml up --build

down:             ## dừng stack
	docker compose down

clean-cache:      ## xoá cache build Docker (ALL=1 để xoá hết)
	scripts/clean-build-cache.sh $(if $(ALL),--all)

db:               ## bật Postgres cho test + dev
	docker compose up -d postgres

test: db          ## pytest toàn workspace
	uv run --all-packages pytest packages -q
	for d in services/agents/*/*/; do uv run --all-packages pytest -q $$d || [ $$? -eq 5 ] || exit 1; done  # one process per agent
	cd apps/backend && $(UV_RUN) pytest -q
	npm test --workspace @stensor/renderer   # RENDER_E2E=1 để render thật (cần Chrome)

test-tts:         ## test của TTS tool (chạy trong image stensor-tts, cần build trước)
	docker run --rm --entrypoint sh -v "$(CURDIR)/services/tools/tts/tests:/srv/tests:ro" \
	  -e PYTHONDONTWRITEBYTECODE=1 stensor-tts:latest -c 'cd /srv && python -m unittest discover -s tests -p "test_*.py"'

scan-secrets:     ## quét secret trong toàn bộ lịch sử git (gitleaks, giá trị được che)
	docker run --rm -v "$(CURDIR):/repo:ro" zricethezav/gitleaks:v8.30.1 \
	  git /repo --redact --no-banner --exit-code 1 --gitleaks-ignore-path /repo/.gitleaksignore

lint:             ## ruff + typecheck TypeScript
	uv run ruff check .
	npm run typecheck --workspaces --if-present

migrate:          ## chạy migration Django (local)
	cd apps/backend && $(UV_RUN) python manage.py migrate

import-legacy:    ## nhập dữ liệu JSON cũ vào Postgres (ARGS="--data-dir … --videos-dir …")
	cd apps/backend && $(UV_RUN) python manage.py import_legacy $(ARGS)

contracts:        ## sinh JSON Schema + TS types từ pydantic contracts
	uv run --all-packages python scripts/gen_contracts.py
