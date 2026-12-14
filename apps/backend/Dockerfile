# syntax=docker/dockerfile:1
# Build context: repository root.
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1 DJANGO_SETTINGS_MODULE=config.settings.prod
WORKDIR /app

# 1) Third-party dependencies (see services/agents/Dockerfile for why every manifest is copied).
COPY uv.lock ./
COPY --parents pyproject.toml apps/*/pyproject.toml packages/*/pyproject.toml services/agents/*/*/pyproject.toml ./
RUN uv sync --frozen --no-dev --no-install-workspace --package stensor-backend

# 2) Only the backend and the shared packages (no agent code).
COPY packages packages
COPY apps/backend apps/backend
RUN uv sync --frozen --no-dev --package stensor-backend

WORKDIR /app/apps/backend
# collectstatic needs no secrets: run it with the dev settings (same STATIC_ROOT).
RUN DJANGO_SETTINGS_MODULE=config.settings.dev /app/.venv/bin/python manage.py collectstatic --noinput
EXPOSE 8000
ENV PATH="/app/.venv/bin:${PATH}"
# Migrations run once in the compose `migrate` service, never in every replica.
CMD ["gunicorn", "config.wsgi", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "120"]
