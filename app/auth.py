"""JWT bearer authentication and role checks."""
import os
import time
import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

load_dotenv()
SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me")
ALGORITHM = "HS256"
TOKEN_LIFETIME = 8 * 3600
bearer = HTTPBearer(auto_error=False)


def make_token(user_id: int, role: str) -> str:
    return jwt.encode({"sub": str(user_id), "role": role, "exp": int(time.time()) + TOKEN_LIFETIME}, SECRET, algorithm=ALGORITHM)


def current_user(creds: HTTPAuthorizationCredentials = Depends(bearer)):
    if creds is None:
        raise HTTPException(401, "Missing token")
    try:
        payload = jwt.decode(creds.credentials, SECRET, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid or expired token")
    return {"id": int(payload["sub"]), "role": payload["role"]}


def require(role: str):
    def dependency(user=Depends(current_user)):
        if user["role"] != role:
            raise HTTPException(403, f"This action is for {role}s only")
        return user
    return dependency
