FROM ghcr.io/astral-sh/uv:0.13.1 AS uv

FROM python:3.13-slim-bookworm AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
COPY brail/pyproject.toml brail/README.md ./brail/
COPY brail/src ./brail/src
RUN uv sync --locked --no-dev --no-editable

FROM python:3.13-slim-bookworm
ARG SUPLAPER_UID=10001
ARG SUPLAPER_GID=10001
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update \
    && apt-get install --yes --no-install-recommends ca-certificates tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid "$SUPLAPER_GID" suplaper \
    && useradd --uid "$SUPLAPER_UID" --gid suplaper --no-create-home suplaper \
    && mkdir /data \
    && chown suplaper:suplaper /data
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
USER suplaper
EXPOSE 8000
STOPSIGNAL SIGTERM
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "from urllib.request import urlopen; r = urlopen('http://127.0.0.1:8000/', timeout=4); assert r.status == 200 and b'<table>' in r.read(); r.close()"]
ENTRYPOINT ["python", "-m", "suplaper.main"]
CMD ["/config/config.toml"]
