FROM node:22-bookworm-slim AS frontend
WORKDIR /build
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    NUMEXPR_NUM_THREADS=1 \
    RAYON_NUM_THREADS=1 \
    MALLOC_ARENA_MAX=2 \
    QUREVA_MODEL_CACHE_SIZE=2 \
    QUREVA_REPORT_CACHE_SIZE=4 \
    QUREVA_GUEST_ONLY=1 \
    PORT=10000
WORKDIR /app
COPY requirements-models.txt requirements-render.txt ./
RUN python -m pip install --no-cache-dir -r requirements-render.txt \
    && useradd --create-home --uid 10001 qureva
COPY --chown=10001:10001 pcos/ ./pcos/
COPY --from=frontend --chown=10001:10001 /build/dist/ ./web/dist/
USER qureva
EXPOSE 10000
CMD ["python", "-m", "pcos.serve"]
