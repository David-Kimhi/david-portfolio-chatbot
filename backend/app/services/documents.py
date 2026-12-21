from __future__ import annotations

import asyncio
from typing import Any

from backend.app.schemas.docs import IngestItem, UpdateItem
from backend.app.services.translation import is_hebrew_text, translate_text
from backend.utils import settings
from backend.utils.chunking import chunk_text
from backend.utils.constants import QUESTION_SYSTEM_PROMPT
from backend.utils.responses import call_llm
from backend.utils.logger import log


def _remove_meta(meta: dict) -> dict:
    return {k: v for k, v in meta.items() if k not in ("parent_id", "chunk_index", "entry_type")}


def _delete_chunks_for(parent_id: str) -> int:
    result = settings.coll.get(where={"parent_id": parent_id}, include=[])
    if result.get("ids"):
        settings.coll.delete(ids=result["ids"])
    return len(result.get("ids", []))


async def _embed_texts(embed_model: Any, texts: list[str]) -> list[list[float]]:
    arr = await asyncio.to_thread(lambda: embed_model.encode(texts, normalize_embeddings=True))
    return arr.tolist()


async def _generate_question_entries(doc_id: str, en_text: str, embed_model: Any):
    q_texts: list[str] = []
    q_metas: list[dict] = []
    q_ids: list[str] = []
    try:
        raw = await call_llm(QUESTION_SYSTEM_PROMPT, en_text, max_tokens=800)
        questions = [ln.strip(" -•\t") for ln in raw.splitlines() if ln.strip()]
        log.info("INGEST | questions=%d | doc=%s", len(questions), doc_id)
        for qi, question in enumerate(questions):
            q_ids.append(f"{doc_id}__q_{qi}")
            q_texts.append(question)
            q_metas.append({"parent_id": doc_id, "entry_type": "question", "question_index": qi})
    except Exception as exc:
        log.warning("INGEST | question_gen_failed | doc=%s | err=%s", doc_id, exc)

    if q_texts:
        q_embs = await _embed_texts(embed_model, q_texts)
        settings.coll.add(documents=q_texts, embeddings=q_embs, metadatas=q_metas, ids=q_ids)
    return len(q_ids)


async def ingest_documents(items: list[IngestItem], embed_model: Any) -> dict:
    if not items:
        return {"ok": True, "count": 0, "doc_chunks": 0, "questions": 0}

    doc_texts_store: list[str] = []
    doc_texts_embed: list[str] = []
    doc_metas: list[dict] = []
    doc_ids: list[str] = []
    english_texts: dict[str, str] = {}

    for item in items:
        original_text = item.text
        header = item.header.strip()
        base_meta = dict(item.meta) if item.meta else {}
        if header:
            base_meta["header"] = header

        source_is_he = is_hebrew_text(original_text)
        source_lang = "he" if source_is_he else "en"

        if source_is_he:
            translated_en = await translate_text(original_text, "en")
            embed_full = translated_en
            unified_full = f"Original (he):\n{original_text}\n\nTranslated (en):\n{translated_en}"
            base_meta["translated_to"] = "en"
        else:
            embed_full = original_text
            unified_full = original_text
            base_meta["translated_to"] = "None"

        if header:
            embed_full = f"{header}\n\n{embed_full}"

        base_meta["source_lang"] = source_lang
        base_meta["entry_type"] = "document"
        english_texts[item.id] = embed_full

        chunks = chunk_text(embed_full)
        unified_chunks = chunk_text(unified_full) if source_is_he else chunks

        for ci, (store_chunk, embed_chunk) in enumerate(zip(unified_chunks, chunks)):
            chunk_id = f"{item.id}__chunk_{ci}"
            chunk_meta = {**base_meta, "parent_id": item.id, "chunk_index": ci}
            doc_texts_store.append(store_chunk)
            doc_texts_embed.append(embed_chunk)
            doc_metas.append(chunk_meta)
            doc_ids.append(chunk_id)

    if doc_texts_embed:
        doc_embs = await _embed_texts(embed_model, doc_texts_embed)
        settings.coll.add(documents=doc_texts_store, embeddings=doc_embs, metadatas=doc_metas, ids=doc_ids)

    q_count = 0
    for doc_id, en_text in english_texts.items():
        q_count += await _generate_question_entries(doc_id, en_text, embed_model)

    log.info("INGEST | OK | doc_chunks=%d | questions=%d", len(doc_ids), q_count)
    return {"ok": True, "count": len(items), "doc_chunks": len(doc_ids), "questions": q_count}


async def list_documents() -> list[dict]:
    result_typed = settings.coll.get(where={"entry_type": "document"}, include=["documents", "metadatas"])
    result_legacy = settings.coll.get(include=["documents", "metadatas"])

    grouped: dict[str, dict] = {}
    for doc_id, document, meta in zip(
        result_typed.get("ids", []),
        result_typed.get("documents", []),
        result_typed.get("metadatas", []),
    ):
        pid = meta.get("parent_id", doc_id)
        if pid not in grouped:
            grouped[pid] = {
                "id": pid,
                "document": document,
                "meta": _remove_meta(meta),
            }
        else:
            grouped[pid]["document"] += "\n" + document

    for doc_id, document, meta in zip(
        result_legacy.get("ids", []),
        result_legacy.get("documents", []),
        result_legacy.get("metadatas", []),
    ):
        if meta.get("entry_type"):
            continue
        pid = meta.get("parent_id", doc_id)
        if pid not in grouped:
            grouped[pid] = {
                "id": pid,
                "document": document,
                "meta": {k: v for k, v in meta.items() if k not in ("parent_id", "chunk_index")},
            }

    return list(grouped.values())


async def delete_document(doc_id: str) -> dict:
    removed = _delete_chunks_for(doc_id)
    if removed == 0:
        settings.coll.delete(ids=[doc_id])
    log.info("DELETE | id=%s | chunks=%d", doc_id, removed)
    return {"ok": True, "id": doc_id}


async def update_document(doc_id: str, item: UpdateItem, embed_model: Any) -> dict:
    removed = _delete_chunks_for(doc_id)
    if removed == 0:
        settings.coll.delete(ids=[doc_id])

    original_text = item.text
    header = item.header.strip()
    base_meta = dict(item.meta) if item.meta else {}
    if header:
        base_meta["header"] = header

    source_is_he = is_hebrew_text(original_text)
    source_lang = "he" if source_is_he else "en"

    if source_is_he:
        translated_en = await translate_text(original_text, "en")
        embed_full = translated_en
        unified_full = f"Original (he):\n{original_text}\n\nTranslated (en):\n{translated_en}"
        base_meta["translated_to"] = "en"
    else:
        embed_full = original_text
        unified_full = original_text
        base_meta["translated_to"] = "None"

    if header:
        embed_full = f"{header}\n\n{embed_full}"

    base_meta["source_lang"] = source_lang
    base_meta["entry_type"] = "document"

    chunks = chunk_text(embed_full)
    unified_chunks = chunk_text(unified_full) if source_is_he else chunks

    store_texts: list[str] = []
    embed_texts: list[str] = []
    chunk_metas: list[dict] = []
    chunk_ids: list[str] = []
    for ci, (store_chunk, embed_chunk) in enumerate(zip(unified_chunks, chunks)):
        chunk_id = f"{doc_id}__chunk_{ci}"
        chunk_meta = {**base_meta, "parent_id": doc_id, "chunk_index": ci}
        store_texts.append(store_chunk)
        embed_texts.append(embed_chunk)
        chunk_metas.append(chunk_meta)
        chunk_ids.append(chunk_id)

    if embed_texts:
        emb_arr = await _embed_texts(embed_model, embed_texts)
        settings.coll.add(documents=store_texts, embeddings=emb_arr, metadatas=chunk_metas, ids=chunk_ids)

    q_texts: list[str] = []
    q_metas: list[dict] = []
    q_ids: list[str] = []
    try:
        raw = await call_llm(QUESTION_SYSTEM_PROMPT, embed_full, max_tokens=800)
        questions = [ln.strip(" -•\t") for ln in raw.splitlines() if ln.strip()]
        for qi, question in enumerate(questions):
            q_ids.append(f"{doc_id}__q_{qi}")
            q_texts.append(question)
            q_metas.append({"parent_id": doc_id, "entry_type": "question", "question_index": qi})
        log.info("UPDATE | questions=%d | id=%s", len(questions), doc_id)
    except Exception as exc:
        log.warning("UPDATE | question_gen_failed | id=%s | err=%s", doc_id, exc)

    if q_texts:
        q_embs = await _embed_texts(embed_model, q_texts)
        settings.coll.add(documents=q_texts, embeddings=q_embs, metadatas=q_metas, ids=q_ids)

    log.info("UPDATE | OK | id=%s | chunks=%d | questions=%d", doc_id, len(chunk_ids), len(q_ids))
    return {"ok": True, "id": doc_id, "chunks": len(chunk_ids), "questions": len(q_ids)}
