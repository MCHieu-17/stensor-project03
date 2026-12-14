# Build context: repository root.
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1 DJANGO_SETTINGS_MODULE=config.settings.prod
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY packages packages
COPY apps/backend apps/backend
COPY services/agents services/agents
RUN uv sync --frozen --no-dev --package stensor-backend
WORKDIR /app/apps/backend
# collectstatic needs no secrets: run it with the dev settings (same STATIC_ROOT).
RUN DJANGO_SETTINGS_MODULE=config.settings.dev /app/.venv/bin/python manage.py collectstatic --noinput
EXPOSE 8000
ENV PATH="/app/.venv/bin:${PATH}"
# Migrations run once in the compose `migrate` service, never in every replica.
CMD ["gunicorn", "config.wsgi", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "120"]
