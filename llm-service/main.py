# llm-service/main.py
"""
LLM Service – the brain of the system.

Uses LangChain + OpenAI to:
  1. Parse natural-language queries into structured intents
  2. Route to the correct microservice(s)
  3. Return a unified response to the API Gateway
"""

import sys
sys.path.insert(0, "/app/shared")

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response

from schemas import QueryRequest, QueryResponse
from llm_engine import LLMEngine
from utils.logger import get_logger

logger = get_logger("llm-service")

app = FastAPI(title="LLM Service", version="1.0.0")

# Instantiate the engine once at startup (loads the LLM chain)
llm_engine = LLMEngine()

# Prometheus metrics
QUERY_COUNT = Counter("llm_queries_total", "Total LLM queries", ["intent"])
QUERY_LATENCY = Histogram("llm_query_latency_seconds", "LLM query latency")


@app.get("/health")
async def health():
    return {"status": "ok", "service": "llm-service"}


@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/llm/query", response_model=QueryResponse)
async def process_query(request: QueryRequest):
    """
    Accept a natural-language airline query, parse intent via LLM,
    then orchestrate calls to downstream services.
    """
    logger.info(f"Processing query for user={request.user_id}: {request.query!r}")

    with QUERY_LATENCY.time():
        try:
            result = await llm_engine.process(request.query, request.user_id)
        except Exception as exc:
            logger.error(f"LLM processing failed: {exc}")
            raise HTTPException(status_code=500, detail=str(exc))

    QUERY_COUNT.labels(intent=result.get("intent", "unknown")).inc()
    return QueryResponse(**result)
