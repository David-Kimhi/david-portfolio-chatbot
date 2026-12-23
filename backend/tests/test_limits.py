import pytest

from backend.app.core.rate_limit import limiter


@pytest.fixture(autouse=True)
def fresh_limits():
    limiter.reset()
    yield
    limiter.reset()


def test_history_must_be_384_real_numbers(app_client):
    for path, field in (("/api/relevance", "text"), ("/api/ask/stream", "question")):
        for bad in ([0.1] * 3, [0.1] * 385, ["x"] * 384):
            res = app_client.post(path, json={field: "Python", "context_embedding": bad})
            assert res.status_code == 422


def test_relevance_meter_is_rate_limited(app_client):
    codes = [app_client.post("/api/relevance", json={"text": "Py"}).status_code for _ in range(61)]
    assert codes[:60] == [200] * 60
    assert codes[60] == 429
