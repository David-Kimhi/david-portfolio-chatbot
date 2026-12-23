import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app import main as app_main
from backend.app.core import security
from backend.app.core.rate_limit import limiter
from backend.utils import settings


FEATURES = ("fastapi", "python", "spark", "docker", "data", "api")


class FakeEmbed:
    def encode(self, texts, normalize_embeddings=True):
        vectors = []
        for text in texts:
            lower = text.lower()
            vec = np.array([float(lower.count(feature)) for feature in FEATURES], dtype=np.float32)
            if not vec.any():
                vec = np.array([float(len(text) % 5)] + [0.0] * (len(FEATURES) - 1), dtype=np.float32)
            if normalize_embeddings:
                norm = np.linalg.norm(vec)
                if norm > 0:
                    vec = vec / norm
            vectors.append(vec)
        return np.vstack(vectors) if vectors else np.empty((0, len(FEATURES)), dtype=np.float32)


class FakeCollection:
    def __init__(self):
        self.store: dict[str, dict] = {}

    @staticmethod
    def _matches(meta: dict, where: dict | None) -> bool:
        if not where:
            return True
        if "$and" in where:
            return all(FakeCollection._matches(meta, clause) for clause in where["$and"])
        for key, value in where.items():
            if meta.get(key) != value:
                return False
        return True

    def add(self, documents, embeddings, metadatas, ids):
        for doc, emb, meta, item_id in zip(documents, embeddings, metadatas, ids):
            self.store[item_id] = {
                "document": doc,
                "embedding": np.array(emb, dtype=np.float32),
                "meta": dict(meta),
            }

    def get(self, where=None, include=None):
        ids = []
        documents = []
        metadatas = []
        for item_id, item in self.store.items():
            if self._matches(item["meta"], where):
                ids.append(item_id)
                documents.append(item["document"])
                metadatas.append(dict(item["meta"]))
        return {"ids": ids, "documents": documents, "metadatas": metadatas}

    def delete(self, ids):
        for item_id in ids:
            self.store.pop(item_id, None)

    def query(self, query_embeddings, n_results, where=None, include=None):
        query = np.array(query_embeddings[0], dtype=np.float32)
        scored = []
        for item_id, item in self.store.items():
            if not self._matches(item["meta"], where):
                continue
            emb = item["embedding"]
            denom = float(np.linalg.norm(query) * np.linalg.norm(emb))
            sim = float(np.dot(query, emb) / denom) if denom else 0.0
            dist = 2.0 * (1.0 - sim)
            scored.append((dist, item_id, item))
        scored.sort(key=lambda entry: entry[0])
        top = scored[:n_results]
        return {
            "ids": [[item_id for _, item_id, _ in top]],
            "documents": [[item["document"] for _, _, item in top]],
            "metadatas": [[dict(item["meta"]) for _, _, item in top]],
            "distances": [[dist for dist, _, _ in top]],
        }


@pytest.fixture(autouse=True)
def fresh_limits():
    """Rate limits are counted in memory, so start every test from zero."""
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture
def fake_embed():
    return FakeEmbed()


@pytest.fixture
def fake_collection():
    return FakeCollection()


@pytest.fixture
def app_client(monkeypatch, fake_embed, fake_collection):
    async def fake_load_embedding_model():
        return fake_embed

    async def fake_init_pool():
        return None

    monkeypatch.setattr(app_main, "load_embedding_model", fake_load_embedding_model)
    monkeypatch.setattr(app_main, "init_pool", fake_init_pool)
    monkeypatch.setattr(settings, "coll", fake_collection)
    monkeypatch.setattr(security, "ADMIN_EMAIL", "admin@example.com")
    monkeypatch.setattr(security, "ADMIN_PASSWORD", "secret")
    monkeypatch.setattr(security, "JWT_SECRET", "test-secret")
    monkeypatch.setattr(security, "JWT_ISS", "portfolio-chat")

    with TestClient(app_main.app) as client:
        yield client
