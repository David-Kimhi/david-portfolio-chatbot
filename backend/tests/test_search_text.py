import asyncio


def test_hebrew_question_is_searched_in_english(monkeypatch):
    from backend.app.services import rag, translation

    calls = []

    async def fake_translate(text, target_lang):
        calls.append((text, target_lang))
        return "What does David do?"

    monkeypatch.setattr(translation, "translate_text", fake_translate)
    rag._search_text_cache.clear()
    assert asyncio.run(rag.search_text("מה דוד עושה")) == "What does David do?"
    assert asyncio.run(rag.search_text("מה דוד עושה")) == "What does David do?"  # cached
    assert asyncio.run(rag.search_text("What does David do?")) == "What does David do?"
    assert calls == [("מה דוד עושה", "en")]
