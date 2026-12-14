# syntax=docker/dockerfile:1
# Shared by every agent service. Build context: repository root.
#   docker build -f services/agents/Dockerfile --build-arg PACKAGE=stensor-marketing-planner \
#     --build-arg APP_DIR=services/agents/marketing/planner --build-arg MODULE=marketing_planner .
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
ARG PACKAGE
ARG APP_DIR
# Python package of the agent (unique per agent, e.g. marketing_planner)
ARG MODULE
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1 AGENT_MODULE=${MODULE}
WORKDIR /app

# 1) Third-party dependencies only. uv needs every workspace member's pyproject.toml to read the
#    lockfile, but not their code, so this layer is reused until a manifest or uv.lock changes.
COPY uv.lock ./
COPY --parents pyproject.toml apps/*/pyproject.toml packages/*/pyproject.toml services/agents/*/*/pyproject.toml ./
RUN uv sync --frozen --no-dev --no-install-workspace --package ${PACKAGE}

# 2) Only the code this agent runs: shared packages + its own folder.
COPY packages packages
COPY ${APP_DIR} ${APP_DIR}
RUN uv sync --frozen --no-dev --package ${PACKAGE}

WORKDIR /app/${APP_DIR}
ENV PATH="/app/.venv/bin:${PATH}"
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn ${AGENT_MODULE}.main:app --host 0.0.0.0 --port 8000"]
