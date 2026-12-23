import asyncio
from contextlib import asynccontextmanager
from typing import List

import os

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from backend.app.core import security
from backend.app.core.rate_limit import limiter
from backend.app.core.startup import load_embedding_model
from backend.app.routes.ask import router as ask_router
from backend.app.routes.auth import router as auth_router
from backend.app.routes.docs import router as docs_router
from backend.app.routes.health import router as health_router
from backend.app.routes.relevance import router as relevance_router
from backend.app.routes.stats import router as stats_router
from backend.app.routes.translate import router as translate_router
from backend.app.services.private_sources import sync_loop
from backend.utils.analytics import init_pool


def _cors_origins() -> List[str]:
    raw = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )
    return [origin.strip() for origin in raw.split(",") if origin.strip()]

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.embed = await load_embedding_model()
    app.state.pg_pool = await init_pool()
    private_sync = asyncio.create_task(sync_loop(app))  # keeps private sources indexed
    yield
    private_sync.cancel()
    if app.state.pg_pool:
        await app.state.pg_pool.close()


def create_app() -> FastAPI:
    app = FastAPI(title="PortfolioChat API", lifespan=lifespan)
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(SessionMiddleware, secret_key=security.JWT_SECRET)
    app.include_router(auth_router)
    app.include_router(translate_router)
    app.include_router(health_router)
    app.include_router(stats_router)
    app.include_router(docs_router)
    app.include_router(relevance_router)
    app.include_router(ask_router)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_origins(),
        allow_methods=["*"],
        allow_headers=["*"],
    )
    return app


app = create_app()
