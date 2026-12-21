import json

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from backend.app.core.rate_limit import limiter
from backend.app.schemas.translate import TranslateReq
from backend.app.services.translation import (
    TRANSLATE_SYSTEM_PROMPT,
    build_translation_prompt,
    translate_text,
)
from backend.utils.responses import stream_llm

router = APIRouter(prefix="/api/translate", tags=["translate"])


@router.post("/")
@limiter.limit("10/minute")
async def translate_route(request: Request, req: TranslateReq) -> str:
    return await translate_text(req.text, req.target_lang.value)


@router.post("/stream")
@limiter.limit("10/minute")
async def translate_stream_route(request: Request, req: TranslateReq):
    text = req.text or ""
    if not text.strip():
        return StreamingResponse(_empty(), media_type="text/event-stream")

    return StreamingResponse(
        stream_llm(
            user_prompt=build_translation_prompt(text, req.target_lang.value),
            ctx_sources=[],
            system_prompt=TRANSLATE_SYSTEM_PROMPT,
        ),
        media_type="application/x-ndjson",
    )


async def _empty():
    yield f"data: {json.dumps({'type': 'sources', 'data': []}, ensure_ascii=False)}\n\n"
