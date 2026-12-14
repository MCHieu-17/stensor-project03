# Shared by every agent service. Build context: repository root.
#   docker build -f services/agents/Dockerfile --build-arg PACKAGE=stensor-marketing-planner \
#     --build-arg APP_DIR=services/agents/marketing/planner .
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
ARG PACKAGE
ARG APP_DIR
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY packages packages
COPY apps/backend apps/backend
COPY services/agents services/agents
RUN uv sync --frozen --no-dev --package ${PACKAGE}
WORKDIR /app/${APP_DIR}
ENV PATH="/app/.venv/bin:${PATH}"
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
