FROM python:3.13-slim

# uv installs the exact dependency versions pinned in uv.lock.
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never

WORKDIR /app
# Dependencies first: this layer stays cached while only the code changes.
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev

COPY config.yaml ./
COPY epoch_service ./epoch_service

ENV PATH="/app/.venv/bin:$PATH"
USER nobody
EXPOSE 8081
CMD ["python", "-m", "epoch_service"]
