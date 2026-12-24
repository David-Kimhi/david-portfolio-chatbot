import time

from fastapi import APIRouter, BackgroundTasks, Request

from backend.app.core.rate_limit import limiter
from backend.app.schemas.chat import RelevanceReq
from backend.app.services.rag import compute_relevance
from backend.utils.analytics import log_event

router = APIRouter(tags=["relevance"])


@router.post("/api/relevance")
@limiter.limit("60/minute")  # runs while typing, and Hebrew text costs a translation call
async def relevance(request: Request, req: RelevanceReq, bg: BackgroundTasks):
    t0 = time.perf_counter()
    score, blended = await compute_relevance(req.text.strip(), req.context_embedding, request.app.state.embed)

    client_ip = request.client.host if request.client else "unknown"
    latency = (time.perf_counter() - t0) * 1000
    bg.add_task(
        log_event,
        request.app.state.pg_pool,
        event_type="relevance",  # the typed text is not saved: it may never be sent
        ip=client_ip,
        score=score,
        latency_ms=latency,
    )
    return {"score": score, "context_embedding": blended}
