FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

RUN groupadd --system --gid 999 nonroot \
 && useradd --system --gid 999 --uid 999 --create-home nonroot

WORKDIR /app

ENV UV_COMPILE_BYTECODE=1
ENV UV_LINK_MODE=copy
ENV UV_NO_DEV=1

RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --no-install-project

COPY . /app
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync

ENV PATH="/app/.venv/bin:$PATH"

RUN mkdir -p /app/data && chown -R nonroot:nonroot /app/data \
 && chmod +x /app/entrypoint.sh

USER nonroot

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
