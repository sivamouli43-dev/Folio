FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 \
    TOKENIZERS_PARALLELISM=false FOLIO_PRODUCTION=1 FOLIO_NEON=1
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 ca-certificates \
    && rm -rf /var/lib/apt/lists/* && useradd -m -u 1000 folio
WORKDIR /app
COPY requirements*.txt ./
RUN pip install --no-cache-dir -r requirements-space.txt
COPY --chown=folio:folio . .
USER folio
EXPOSE 7860
CMD ["gunicorn", "app:app", "--bind", "0.0.0.0:7860", "--workers", "1", "--threads", "2", "--timeout", "180", "--no-control-socket"]
