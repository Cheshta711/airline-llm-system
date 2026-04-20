FROM python:3.11-slim

WORKDIR /app

# Copy shared library first (used by all services)
COPY shared/ ./shared/

COPY api-gateway/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY api-gateway/ .

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
