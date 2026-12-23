def test_history_must_be_384_real_numbers(app_client):
    for path, field in (("/api/relevance", "text"), ("/api/ask/stream", "question")):
        for bad in ([0.1] * 3, [0.1] * 385, ["x"] * 384):
            res = app_client.post(path, json={field: "Python", "context_embedding": bad})
            assert res.status_code == 422


def test_relevance_meter_is_rate_limited(app_client):
    codes = [app_client.post("/api/relevance", json={"text": "Py"}).status_code for _ in range(61)]
    assert codes[:60] == [200] * 60
    assert codes[60] == 429


def test_login_attempts_are_rate_limited(app_client):
    def attempt(password):
        return app_client.post("/api/auth/login", json={"email": "admin@example.com", "password": password}).status_code

    assert [attempt("guess") for _ in range(5)] == [401] * 5
    assert attempt("secret") == 429  # even the right password has to wait
