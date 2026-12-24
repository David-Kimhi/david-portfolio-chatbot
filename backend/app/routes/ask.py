import time

from fastapi import APIRouter, BackgroundTasks, Request
from fastapi.responses import StreamingResponse

from backend.app.core.rate_limit import limiter
from backend.app.schemas.chat import AskReq
from backend.app.services.private_sources import read_instructions
from backend.app.services.rag import build_answer_context
from backend.app.services.translation import is_hebrew_text
from backend.utils.constants import build_system_prompt
from backend.utils.analytics import log_event
from backend.utils.responses import stream_llm
from backend.utils.logger import log

router = APIRouter(tags=["chat"])


@router.post("/api/ask/stream")
@limiter.limit("10/minute")
async def ask_stream(request: Request, req: AskReq, bg: BackgroundTasks):
    client_ip = request.client.host if request.client else "unknown"
    q_preview = req.question[:80] + "…" if len(req.question) > 80 else req.question
    log.debug("ASK | ip=%s | q=%r", client_ip, q_preview)
    t0 = time.perf_counter()

    user_prompt, ctx_sources, blended = await build_answer_context(
        req.question,
        req.context_embedding,
        request.app.state.embed,
        req.previous,
    )

    latency = (time.perf_counter() - t0) * 1000
    bg.add_task(
        log_event,
        request.app.state.pg_pool,
        event_type="ask",
        ip=client_ip,
        question=req.question,
        language=None,
        score=None,
        sources_count=len(ctx_sources),
        latency_ms=latency,
    )

    return StreamingResponse(
        stream_llm(
            user_prompt,
            ctx_sources,
            system_prompt=build_system_prompt(read_instructions(), hebrew=is_hebrew_text(req.question)),
            context_embedding=blended,
            with_suggestion=True,
        ),
        media_type="application/x-ndjson",
    )
