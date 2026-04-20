FROM python:3.11-slim

WORKDIR /app

COPY shared/ ./shared/

COPY recommendation-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY recommendation-service/ .

EXPOSE 8003

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8003", "--workers", "2"]
