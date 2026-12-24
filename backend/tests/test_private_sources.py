import asyncio

from backend.app.services import documents as documents_service
from backend.app.services import private_sources as ps
from backend.utils import settings
from backend.utils.constants import build_system_prompt

FACTS = """# Jane Doe — Work History

Notes for editors: this preamble is never indexed.

## Confirmed experience

### Acme — Data Engineer
- Built Python pipelines.

### Beta Corp — Backend Developer
- Wrote FastAPI services.

## Unconfirmed / do not claim
- Ran a 500-node cluster.

## Side projects
Personal projects, not paid work.

### Scheduler app
- A live scheduling site.
"""

GOALS = """# Goals

## What Jane wants (2026-01-01)
- Wants backend product roles.
- Minimum salary: 99k per month.

## Application history
- Applied to Acme.
"""


def test_split_sections_skips_unconfirmed_and_keeps_parent_context():
    sections = dict(ps.split_sections(FACTS, ["do not claim"]))
    assert list(sections) == [
        "Confirmed experience › Acme — Data Engineer",
        "Confirmed experience › Beta Corp — Backend Developer",
        "Side projects › Scheduler app",
    ]
    assert "Personal projects, not paid work." in sections["Side projects › Scheduler app"]
    assert not any("500-node" in text or "preamble" in text for text in sections.values())


def test_display_title_drops_bracket_notes():
    assert ps.display_title("Side projects (confirmed 2026-01-01) › App (unfinished)") == "Side projects › App"


def test_instructions_take_one_section_and_drop_skip_words(tmp_path, monkeypatch):
    (tmp_path / "goals.md").write_text(GOALS)
    monkeypatch.setattr(ps, "PRIVATE_DIR", tmp_path)
    monkeypatch.setattr(ps, "INSTRUCTIONS_FILE", "goals.md")
    monkeypatch.setattr(ps, "INSTRUCTIONS_SECTION", "What Jane wants")
    monkeypatch.setattr(ps, "INSTRUCTIONS_SKIP_WORDS", ["salary"])

    text = ps.read_instructions()
    assert "backend product roles" in text
    assert "99k" not in text and "Applied to Acme" not in text
    assert "<background>" in build_system_prompt(text)
    assert "<background>" not in build_system_prompt("")


def test_sync_indexes_only_changes(tmp_path, monkeypatch, fake_embed, fake_collection):
    calls = []

    async def fake_call_llm(system_prompt, user_prompt, max_tokens=4000):
        calls.append(user_prompt)
        return "What did Jane build?"

    monkeypatch.setattr(settings, "coll", fake_collection)
    monkeypatch.setattr(documents_service, "call_llm", fake_call_llm)
    monkeypatch.setattr(ps, "PRIVATE_DIR", tmp_path)
    monkeypatch.setattr(ps, "PRIVACY_FILE", tmp_path / "privacy.md")
    monkeypatch.setattr(ps, "FACT_FILES", ["facts.md"])
    monkeypatch.setattr(ps, "FACT_SKIP_HEADINGS", ["do not claim"])
    facts = tmp_path / "facts.md"

    facts.write_text(FACTS)
    assert asyncio.run(ps.sync_private_facts(fake_embed)) == {"changed": 3, "removed": 0, "total": 3}

    # Nothing changed: no new LLM calls.
    calls.clear()
    assert asyncio.run(ps.sync_private_facts(fake_embed))["changed"] == 0
    assert calls == []

    # One section edited, one deleted.
    facts.write_text(FACTS.replace("Built Python pipelines.", "Built Spark pipelines.").replace(
        "### Beta Corp — Backend Developer\n- Wrote FastAPI services.\n", ""))
    assert asyncio.run(ps.sync_private_facts(fake_embed)) == {"changed": 1, "removed": 1, "total": 2}
    docs = fake_collection.get(where={"entry_type": "document"})["documents"]
    assert any("Spark" in d for d in docs) and not any("FastAPI services" in d for d in docs)

    # The privacy page is indexed too, as a source that links to it.
    (tmp_path / "privacy.md").write_text("## Are questions saved?\nYes.")
    assert asyncio.run(ps.sync_private_facts(fake_embed)) == {"changed": 1, "removed": 0, "total": 3}
    metas = fake_collection.get(where={"parent_id": ps.PRIVACY_ID})["metadatas"]
    assert metas[0]["url"] == "/privacy"
