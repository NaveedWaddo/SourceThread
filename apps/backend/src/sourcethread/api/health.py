"""Process liveness only; dependency readiness belongs to S1-03."""

from typing import Literal

from fastapi import APIRouter, Response
from pydantic import BaseModel

router = APIRouter(prefix="/api/v1/health", tags=["health"])


class LivenessResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: Literal["sourcethread-api"] = "sourcethread-api"


@router.get("/live", response_model=LivenessResponse)
async def liveness(response: Response) -> LivenessResponse:
    response.headers["Cache-Control"] = "no-store"
    return LivenessResponse()
