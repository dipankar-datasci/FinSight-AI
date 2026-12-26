FROM node:22-slim AS ui
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 FINSIGHT_HOME=/app/data FINSIGHT_STATIC_DIR=/app/frontend/dist
COPY pyproject.toml ./
COPY src/ ./src/
COPY requirements-ml.txt ./
RUN pip install --no-cache-dir .
ARG INSTALL_ML=false
RUN if [ "$INSTALL_ML" = "true" ]; then pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu && pip install --no-cache-dir -r requirements-ml.txt; fi
COPY --from=ui /build/dist ./frontend/dist
# Ship a self-contained fictional fixture so a fresh Compose named volume is
# populated by Docker and the UI is usable on its first start.
RUN mkdir -p /app/reports && finsight demo-init --snapshot demo
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=4)"
CMD ["uvicorn","finsight.api:app","--host","0.0.0.0","--port","8000"]
