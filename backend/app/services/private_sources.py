"""Private sources: markdown files kept OUTSIDE this repo (for example a CV fact bank).

Everything here is configured in .env, and the folder is mounted read-only into the
container (see docker-compose.yml). Nothing from it is ever committed.

Two kinds of file:

- Fact files (FACT_FILES): split into sections by their ## / ### headings. Each section
  becomes a document the bot can answer from. A section whose heading contains a skip
  word (FACT_SKIP_HEADINGS, e.g. "do not claim") is never indexed.
- One instructions file (INSTRUCTIONS_FILE): its text, or just one ## section of it
  (INSTRUCTIONS_SECTION), is added to the bot's instructions. Lines containing a skip
  word (INSTRUCTIONS_SKIP_WORDS, e.g. "salary") are dropped first.

A background loop checks the files every PRIVATE_SYNC_MINUTES and re-indexes only the
sections whose text changed, so editing the fact bank updates the bot by itself.

The same loop also indexes one public file, the site's privacy page (PRIVACY_FILE), so the
bot can answer "does David see our conversation?".
"""
from __future__ import annotations

import asyncio
import hashlib
import os
import re
from pathlib import Path
from typing import Any

from backend.app.schemas.docs import IngestItem
from backend.app.services.documents import delete_document, ingest_documents
from backend.utils import settings
from backend.utils.logger import log


def _words(env_name: str, default: str) -> list[str]:
    raw = os.getenv(env_name, default)
    return [w.strip().lower() for w in raw.split(",") if w.strip()]


PRIVATE_DIR = Path(os.getenv("PRIVATE_DIR", "/app/private"))
FACT_FILES = _words("FACT_FILES", "facts.md")
FACT_SKIP_HEADINGS = _words("FACT_SKIP_HEADINGS", "do not claim")
INSTRUCTIONS_FILE = os.getenv("INSTRUCTIONS_FILE", "instructions.md")
INSTRUCTIONS_SECTION = os.getenv("INSTRUCTIONS_SECTION", "")
INSTRUCTIONS_SKIP_WORDS = _words("INSTRUCTIONS_SKIP_WORDS", "salary")
SYNC_MINUTES = float(os.getenv("PRIVATE_SYNC_MINUTES", "5"))

SOURCE_KIND = "private"  # marks the sections this loop manages in the vector store

PRIVACY_FILE = Path(os.getenv("PRIVACY_FILE", "/app/public/privacy.md"))  # copied in by the Dockerfile
PRIVACY_ID = "public:privacy"


# ---------- reading the markdown ----------

def split_sections(markdown: str, skip_headings: list[str]) -> list[tuple[str, str]]:
    """Return (title, text) for each section.

    A ### section keeps its ## parent heading and the parent's intro text, so the bot
    knows, for example, that a project is listed under "Side projects".
    """
    sections: list[tuple[str, str]] = []
    h2, h2_intro, h3, h3_body = None, [], None, []
    h2_has_children = False

    def skipped(*headings: str | None) -> bool:
        text = " ".join(h for h in headings if h).lower()
        return any(word in text for word in skip_headings)

    def close_h3():
        if h2 and h3 and "".join(h3_body).strip() and not skipped(h2, h3):
            intro = "\n".join(h2_intro).strip()
            text = f"## {h2}\n{intro}\n\n### {h3}\n" + "\n".join(h3_body).strip()
            sections.append((f"{h2} › {h3}", text.strip()))

    def close_h2():
        if h2 and not h2_has_children and "".join(h2_intro).strip() and not skipped(h2):
            sections.append((h2, f"## {h2}\n" + "\n".join(h2_intro).strip()))

    for line in markdown.splitlines():
        if line.startswith("## "):
            close_h3()
            close_h2()
            h2, h2_intro, h3, h3_body, h2_has_children = line[3:].strip(), [], None, [], False
        elif line.startswith("### "):
            close_h3()
            h3, h3_body, h2_has_children = line[4:].strip(), [], True
        elif h3 is not None:
            h3_body.append(line)
        elif h2 is not None:
            h2_intro.append(line)
        # lines before the first ## (title, notes to editors) are ignored
    close_h3()
    close_h2()
    return sections


def display_title(title: str) -> str:
    """What visitors see as the source name: the heading without notes in brackets,
    e.g. "Side projects (confirmed 2026-12-06) › App" -> "Side projects › App"."""
    return re.sub(r"\s*\([^)]*\)", "", title).strip()


def read_instructions() -> str:
    """The private instructions text, or "" if there is none."""
    path = PRIVATE_DIR / INSTRUCTIONS_FILE
    if not INSTRUCTIONS_FILE or not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8")
    if INSTRUCTIONS_SECTION:
        wanted = INSTRUCTIONS_SECTION.lower()
        text = next((body for title, body in split_sections(text, []) if title.lower().startswith(wanted)), "")
    kept = [ln for ln in text.splitlines() if not any(w in ln.lower() for w in INSTRUCTIONS_SKIP_WORDS)]
    return "\n".join(kept).strip()


# ---------- keeping the vector store in sync ----------

def _section_id(file_name: str, title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60]
    return f"private:{Path(file_name).stem}:{slug}"


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


async def sync_private_facts(embed_model: Any) -> dict:
    """Index new or changed sections, remove deleted ones. Unchanged ones cost nothing."""
    wanted: dict[str, tuple[str, str]] = {}  # id -> (title, text)
    for file_name in FACT_FILES:
        path = PRIVATE_DIR / file_name
        if not path.is_file():
            continue
        for title, text in split_sections(path.read_text(encoding="utf-8"), FACT_SKIP_HEADINGS):
            wanted[_section_id(file_name, title)] = (title, text)
    if PRIVACY_FILE.is_file():
        wanted[PRIVACY_ID] = ("Privacy", PRIVACY_FILE.read_text(encoding="utf-8"))

    stored = settings.coll.get(where={"source_kind": SOURCE_KIND}, include=["metadatas"])
    stored_hash = {m.get("parent_id"): m.get("content_hash") for m in stored.get("metadatas", [])}

    changed = [
        IngestItem(id=sid, text=text, meta={
            "title": display_title(title),
            "source_kind": SOURCE_KIND,
            "content_hash": _hash(title + text),
            **({"url": "/privacy"} if sid == PRIVACY_ID else {}),  # makes the source a link
        })
        for sid, (title, text) in wanted.items()
        if stored_hash.get(sid) != _hash(title + text)
    ]
    removed = [sid for sid in stored_hash if sid not in wanted]

    for sid in removed + [item.id for item in changed if item.id in stored_hash]:
        await delete_document(sid)
    if changed:
        await ingest_documents(changed, embed_model)

    if changed or removed:
        log.info("PRIVATE | synced | changed=%d | removed=%d | total=%d", len(changed), len(removed), len(wanted))
    return {"changed": len(changed), "removed": len(removed), "total": len(wanted)}


async def sync_loop(app) -> None:
    """Runs for the life of the API (started in main.py)."""
    if not PRIVATE_DIR.is_dir():
        log.info("PRIVATE | no folder at %s, private sources off", PRIVATE_DIR)
        return
    while True:
        try:
            await sync_private_facts(app.state.embed)
        except Exception as exc:  # a bad edit in the file must not stop the API
            log.warning("PRIVATE | sync_failed | %s", exc)
        await asyncio.sleep(SYNC_MINUTES * 60)
