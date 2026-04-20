FROM python:3.11-slim

WORKDIR /app

COPY shared/ ./shared/

COPY llm-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY llm-service/ .

EXPOSE 8001

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001", "--workers", "1"]
