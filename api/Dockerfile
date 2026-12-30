# =============================================================================
# Microservice NLP FastAPI (Multi-stage build, non-root, image minimale)
# =============================================================================
FROM python:3.11-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY api/requirements.txt /build/requirements.txt
RUN pip install --upgrade pip && pip install -r /build/requirements.txt

# -----------------------------------------------------------------------------
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

RUN groupadd --gid 10001 novadar \
    && useradd --uid 10001 --gid 10001 --create-home --shell /bin/bash novadar

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --chown=novadar:novadar api/ /app/api/
COPY --chown=novadar:novadar ml/__init__.py /app/ml/__init__.py
COPY --chown=novadar:novadar ml/inference_utils.py /app/ml/inference_utils.py
COPY --chown=novadar:novadar ml/artifacts/classifieur_themes.joblib /app/ml/artifacts/classifieur_themes.joblib

USER novadar
EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)" || exit 1

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
