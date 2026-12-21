# backend/utils/responses.py
"""The two ways the app talks to the LLM (Claude):

- call_llm():   wait for the whole answer (question generation, translation).
- stream_llm(): send the answer to the browser piece by piece, as Claude writes it.
"""
import json
from typing import Any, List, Optional

from backend.utils.constants import LLM_EFFORT, MODEL, SECURE_SYSTEM_PROMPT
from backend.utils.logger import log
from backend.utils.settings import get_llm_client


async def call_llm(system_prompt: str, user_prompt: str, max_tokens: int = 4000) -> str:
    """Non-streaming call: returns the full answer text ("" if Claude declined)."""
    resp = await get_llm_client().messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
        output_config={"effort": LLM_EFFORT},
    )
    if resp.stop_reason == "refusal":
        log.warning("LLM | refusal | request_id=%s", resp._request_id)
        return ""
    return "".join(block.text for block in resp.content if block.type == "text")


async def stream_llm(
    user_prompt: str,
    ctx_sources: Optional[List[Any]] = None,
    *,
    system_prompt: Optional[str] = None,
    max_tokens: int = 4000,
    context_embedding: Optional[List[float]] = None,
):
    """Streaming call. Yields NDJSON lines for the browser:

      {"type":"chunk","data":"..."}     one per piece of text, as it arrives
      {"type":"error","data":"..."}     if the call fails
      {"type":"sources","data":[...]}   last line: sources + context embedding
    """
    try:
        async with get_llm_client().messages.stream(
            model=MODEL,
            max_tokens=max_tokens,
            system=system_prompt or SECURE_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_prompt}],
            output_config={"effort": LLM_EFFORT},
        ) as stream:
            async for text in stream.text_stream:
                yield json.dumps({"type": "chunk", "data": text}, ensure_ascii=False) + "\n"
            final = await stream.get_final_message()
            if final.stop_reason == "refusal":
                log.warning("LLM | refusal | request_id=%s", final._request_id)
    except Exception as exc:  # network, auth, no credits: tell the browser instead of hanging
        log.error("LLM | stream_failed | %s", exc)
        yield json.dumps({"type": "error", "data": "llm_unavailable"}) + "\n"
        return

    payload: dict[str, Any] = {"type": "sources", "data": ctx_sources or []}
    if context_embedding is not None:
        payload["context_embedding"] = context_embedding
    yield json.dumps(payload, ensure_ascii=False) + "\n"
