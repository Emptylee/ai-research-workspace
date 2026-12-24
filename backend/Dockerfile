# syntax=docker/dockerfile:1

FROM python:3.12-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

# uv 从 PyPI 安装（不走 ghcr.io 的镜像，避免拉镜像时的 401/网络问题）。版本与本地保持一致。
RUN pip install --no-cache-dir uv==0.13.13

COPY pyproject.toml uv.lock ./
# 下载缓存放进 BuildKit cache mount：可跨构建复用，但不会写进镜像层（否则白占 ~1.5GB）。
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

COPY alembic ./alembic
COPY alembic.ini ./
COPY app ./app
COPY ingest ./ingest
COPY scripts ./scripts
COPY entrypoint.sh ./entrypoint.sh
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev \
    && chmod +x /app/entrypoint.sh

ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
