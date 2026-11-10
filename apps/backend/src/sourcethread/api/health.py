"""Process liveness and bounded database/schema readiness."""

from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel
from starlette.responses import JSONResponse

from sourcethread.db.runtime import Readiness

router = APIRouter(prefix="/api/v1/health", tags=["health"])


class LivenessResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: Literal["sourcethread-api"] = "sourcethread-api"


@router.get("/live", response_model=LivenessResponse)
async def liveness(response: Response) -> LivenessResponse:
    response.headers["Cache-Control"] = "no-store"
    return LivenessResponse()


@router.get("/ready", responses={503: {"description": "Database or schema not ready"}})
async def readiness(request: Request) -> JSONResponse:
    result: Readiness = await request.app.state.readiness_probe()
    return JSONResponse(
        result.body(),
        status_code=200 if result.ready else 503,
        headers={"Cache-Control": "no-store"},
    )
