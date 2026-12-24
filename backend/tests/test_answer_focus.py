import asyncio

from backend.app.services import rag
from backend.utils import settings
from backend.utils.constants import build_system_prompt


def test_weak_matches_are_dropped_and_best_comes_first(monkeypatch, fake_embed, fake_collection):
    monkeypatch.setattr(settings, "coll", fake_collection)
    hits = {"ok": 0.5, "best": 0.4, "weak": 0.9}  # distance: smaller is closer
    for pid in hits:
        fake_collection.add([pid], [[1.0]], [{"parent_id": pid, "entry_type": "document", "title": pid}], [pid])
    monkeypatch.setattr(fake_collection, "query", lambda **_: {
        "documents": [list(hits)],
        "metadatas": [[{"parent_id": pid} for pid in hits]],
        "distances": [list(hits.values())],
    })
    _, sources, _ = asyncio.run(rag.build_answer_context("Is David a good fit?", None, fake_embed))
    assert [s["title"] for s in sources] == ["best", "ok"]


def test_hebrew_rules_only_for_hebrew_questions():
    assert "natural Hebrew" in build_system_prompt("goals", hebrew=True)
    assert "natural Hebrew" not in build_system_prompt("goals")
