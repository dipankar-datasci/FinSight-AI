FROM node:22-slim AS ui
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 FINSIGHT_HOME=/app/data FINSIGHT_STATIC_DIR=/app/frontend/dist FINSIGHT_REPORTS_DIR=/app/bundled_reports
COPY pyproject.toml ./
COPY src/ ./src/
COPY configs/ ./configs/
COPY requirements-ml.txt ./
RUN pip install --no-cache-dir .
ARG INSTALL_ML=false
RUN if [ "$INSTALL_ML" = "true" ]; then pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu && pip install --no-cache-dir -r requirements-ml.txt; fi
COPY --from=ui /build/dist ./frontend/dist
# Ship a self-contained fictional fixture and a freshly measured fixture
# benchmark. The bundled report remains separate from optional host reports.
RUN mkdir -p /app/reports /app/app_data /app/bundled_reports \
    && finsight demo-init --snapshot demo \
    && finsight make-eval --snapshot demo --out /tmp/finsight-demo-cases \
    && finsight evaluate --snapshot demo --cases /tmp/finsight-demo-cases/test.jsonl \
        --out /app/bundled_reports/demo_fixture --backend rules --reranker lexical --modes agentic \
    && rm -rf /tmp/finsight-demo-cases
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=4)"
CMD ["uvicorn","finsight.api:app","--host","0.0.0.0","--port","8000"]
