from fastapi import APIRouter, Request

from backend.utils.analytics import get_stats

router = APIRouter(tags=["stats"])


@router.get("/api/stats")
async def stats(request: Request):
    return await get_stats(request.app.state.pg_pool)
