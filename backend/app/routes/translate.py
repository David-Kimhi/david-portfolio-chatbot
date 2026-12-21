import json

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from backend.app.schemas.translate import TranslateReq
from backend.app.services.translation import (
    TRANSLATE_SYSTEM_PROMPT,
    build_translation_prompt,
    translate_text,
)
from backend.utils.responses import stream_llm

router = APIRouter(prefix="/api/translate", tags=["translate"])


@router.post("/")
async def translate_route(req: TranslateReq) -> str:
    return await translate_text(req.text, req.target_lang.value)


@router.post("/stream")
async def translate_stream_route(req: TranslateReq):
    text = req.text or ""
    if not text.strip():
        return StreamingResponse(_empty(), media_type="text/event-stream")

    return StreamingResponse(
        stream_llm(
            user_prompt=build_translation_prompt(text, req.target_lang.value),
            ctx_sources=[],
            system_prompt=TRANSLATE_SYSTEM_PROMPT,
            temperature=0.0,
        ),
        media_type="application/x-ndjson",
    )


async def _empty():
    yield f"data: {json.dumps({'type': 'sources', 'data': []}, ensure_ascii=False)}\n\n"
