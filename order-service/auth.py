# JWT check. Tokens are created by user-service; here we only VERIFY them
# locally with the shared SECRET_KEY (no call to user-service).
import os

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")
ALGORITHM = "HS256"

bearer = HTTPBearer(auto_error=False)


def get_token_payload(
    creds: HTTPAuthorizationCredentials = Depends(bearer),
) -> dict:
    """Returns the token claims (sub, email, exp) or raises 401."""
    if creds is None:
        raise HTTPException(status_code=401, detail="Missing token")
    try:
        payload = jwt.decode(creds.credentials, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")
    if not payload.get("sub"):
        raise HTTPException(status_code=401, detail="Invalid token")
    return payload


def get_current_user_id(payload: dict = Depends(get_token_payload)) -> str:
    """Returns only the user id ('sub' claim)."""
    return payload["sub"]
