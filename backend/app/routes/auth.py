from fastapi import APIRouter, HTTPException

from backend.app.core import security
from backend.app.schemas.auth import LoginReq

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login")
async def login(req: LoginReq):
    if req.email.strip().lower() != security.ADMIN_EMAIL.lower() or req.password != security.ADMIN_PASSWORD:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return {"access_token": security.create_access_token(req.email), "token_type": "bearer"}
