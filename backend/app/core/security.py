import os
import secrets
import time

from dotenv import load_dotenv
from fastapi import Header, HTTPException
from jose import JWTError, jwt

load_dotenv()

ADMIN_EMAIL = (os.getenv("ADMIN_EMAIL") or "").strip()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD") or ""
# No JWT_SECRET set? Use a random one: safe, but admin logins end when the API restarts.
JWT_SECRET = os.getenv("JWT_SECRET") or secrets.token_urlsafe(32)
JWT_ISS = os.getenv("JWT_ISS", "portfolio-chat")


def create_access_token(subject: str) -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "sub": subject,
            "iss": JWT_ISS,
            "iat": now,
            "exp": now + 60 * 30,
        },
        JWT_SECRET,
        algorithm="HS256",
    )


async def require_jwt(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing token")
    token = authorization.split(" ", 1)[1]
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        if payload.get("iss") != JWT_ISS:
            raise HTTPException(401, "Bad issuer")
        return payload
    except JWTError:
        raise HTTPException(401, "Invalid or expired token")
