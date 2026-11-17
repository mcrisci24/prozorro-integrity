# API image. The research code (analysis/) and data (data/gold, data/silver) are mounted read-only at run
# time, never baked into the image; Snowflake credentials come from a read-only mounted connections.toml.
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /srv/api
RUN useradd --create-home --uid 10001 app
COPY pyproject.toml ./
COPY app ./app
COPY scripts ./scripts
RUN pip install --no-cache-dir ".[postgres,redis]" && mkdir -p var && chown -R app:app /srv/api
USER app
ENV PIP_REPO_ROOT=/repo PIP_ENV=production
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health').status==200 else 1)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--proxy-headers"]
