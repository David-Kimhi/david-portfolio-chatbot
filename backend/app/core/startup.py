import asyncio

from sentence_transformers import SentenceTransformer

from backend.utils.logger import log


async def load_embedding_model() -> SentenceTransformer:
    """Load the embedding model off the event loop."""
    log.info("STARTUP | loading embedding model…")
    model = await asyncio.to_thread(SentenceTransformer, "all-MiniLM-L6-v2")
    log.info("STARTUP | embedding model ready")
    return model
