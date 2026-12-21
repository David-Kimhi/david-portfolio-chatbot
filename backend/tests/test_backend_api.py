import json

from backend.app.routes import ask as ask_route
from backend.app.services import documents as documents_service
from backend.utils import settings


async def _fake_call_llm(system_prompt: str, user_prompt: str, max_tokens: int = 600) -> str:
    if "FastAPI" in user_prompt or "Python" in user_prompt:
        return (
            "What is David's experience with FastAPI and Python?\n"
            "Which backend stack did David use?"
        )
    return "What is David's experience with FastAPI and Python?"


class _FakeTranslationResponse:
    def __init__(self, output_text: str):
        self.output_text = output_text


class _FakeTranslationClient:
    class _Responses:
        async def create(self, *args, **kwargs):
            return _FakeTranslationResponse("שלום")

    responses = _Responses()


def test_health_auth_translate_and_documents_flow(app_client, monkeypatch):
    assert app_client.get("/api/health").json() == {"ok": True}

    bad_login = app_client.post("/api/auth/login", json={"email": "wrong@example.com", "password": "nope"})
    assert bad_login.status_code == 401

    login = app_client.post(
        "/api/auth/login",
        json={"email": "admin@example.com", "password": "secret"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    monkeypatch.setattr(documents_service, "call_llm", _fake_call_llm)
    monkeypatch.setattr(settings, "get_async_openai", lambda: _FakeTranslationClient())

    ingest_payload = [
        {
            "id": "cv",
            "text": "David built backend systems in Python with FastAPI and Docker.",
            "header": "Professional CV",
            "meta": {"title": "CV", "url": "https://example.com/cv"},
        }
    ]
    ingest = app_client.post(
        "/api/ingest",
        json=ingest_payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert ingest.status_code == 200
    assert ingest.json()["count"] == 1
    assert ingest.json()["questions"] >= 1

    docs = app_client.get("/api/docs", headers={"Authorization": f"Bearer {token}"})
    assert docs.status_code == 200
    assert docs.json()["docs"][0]["meta"]["title"] == "CV"

    update = app_client.put(
        "/api/docs/cv",
        json={
            "text": "David built backend systems in Python with FastAPI, Docker, and data APIs.",
            "header": "Updated CV",
            "meta": {"title": "CV", "url": "https://example.com/cv"},
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert update.status_code == 200
    assert update.json()["ok"] is True

    translate = app_client.post(
        "/api/translate/",
        json={"text": "Hello", "target_lang": "he"},
    )
    assert translate.status_code == 200
    assert translate.json() == "שלום"

    deleted = app_client.delete(
        "/api/docs/cv",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert deleted.status_code == 200
    assert deleted.json() == {"ok": True, "id": "cv"}


def test_relevance_and_streamed_answer_flow(app_client, monkeypatch):
    monkeypatch.setattr(documents_service, "call_llm", _fake_call_llm)

    login = app_client.post(
        "/api/auth/login",
        json={"email": "admin@example.com", "password": "secret"},
    )
    token = login.json()["access_token"]

    app_client.post(
        "/api/ingest",
        json=[
            {
                "id": "cv",
                "text": "David built backend systems in Python with FastAPI and Docker.",
                "header": "Professional CV",
                "meta": {"title": "CV", "url": "https://example.com/cv"},
            }
        ],
        headers={"Authorization": f"Bearer {token}"},
    )

    relevance = app_client.post(
        "/api/relevance",
        json={"text": "What is David's experience with FastAPI and Python?", "context_embedding": None},
    )
    assert relevance.status_code == 200
    assert relevance.json()["score"] > 0
    assert relevance.json()["context_embedding"] is not None

    async def fake_stream_llm(user_prompt, ctx_sources=None, **kwargs):
        yield json.dumps({"type": "chunk", "data": "David uses FastAPI and Python."}, ensure_ascii=False) + "\n"
        yield json.dumps(
            {
                "type": "sources",
                "data": ctx_sources or [],
                "context_embedding": [0.2, 0.3, 0.4],
            },
            ensure_ascii=False,
        ) + "\n"

    monkeypatch.setattr(ask_route, "stream_llm", fake_stream_llm)

    with app_client.stream(
        "POST",
        "/api/ask/stream",
        json={"question": "What is David's experience with FastAPI and Python?", "context_embedding": None},
    ) as response:
        assert response.status_code == 200
        lines = [line for line in response.iter_lines() if line]

    parsed = [json.loads(line) for line in lines]
    assert parsed[0]["type"] == "chunk"
    assert parsed[-1]["type"] == "sources"
    assert parsed[-1]["data"][0]["title"] == "CV"
