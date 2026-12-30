# =============================================================================
# Application Streamlit BI & Assistant IA (Multi-stage build, non-root)
# =============================================================================
FROM python:3.11-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY bi/requirements.txt /build/requirements.txt
RUN pip install --upgrade pip && pip install -r /build/requirements.txt

# -----------------------------------------------------------------------------
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

RUN apt-get update && apt-get install -y --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 novadar \
    && useradd --uid 10001 --gid 10001 --create-home --shell /bin/bash novadar

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --chown=novadar:novadar .streamlit/ /app/.streamlit/
COPY --chown=novadar:novadar logo/ /app/logo/
COPY --chown=novadar:novadar bi/__init__.py bi/app.py bi/composants.py /app/bi/
COPY --chown=novadar:novadar assistant/ /app/assistant/
COPY --chown=novadar:novadar analytics/ /app/analytics/
COPY --chown=novadar:novadar ml/__init__.py ml/inference_utils.py /app/ml/

USER novadar
EXPOSE 8501

HEALTHCHECK --interval=15s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=3)" || exit 1

CMD ["streamlit", "run", "bi/app.py", "--server.port", "8501", "--server.address", "0.0.0.0"]
