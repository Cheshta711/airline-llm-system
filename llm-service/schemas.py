# llm-service/schemas.py
from pydantic import BaseModel
from typing import Any, Dict, Optional


class QueryRequest(BaseModel):
    query: str
    user_id: str


class QueryResponse(BaseModel):
    intent: str
    status: str                      # success | clarification_needed | error
    message: str
    parsed: Dict[str, Any]           # raw parsed intent object
    data: Optional[Any] = None       # downstream service response
