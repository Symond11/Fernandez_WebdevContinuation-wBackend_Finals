import os
import secrets
import time

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlmodel import Session, delete

from database import get_db
from models import LoginSession, Users

SECRET = os.getenv("JWT_SECRET") or secrets.token_hex(32)
if len(SECRET.encode()) < 32:
    raise RuntimeError("Use at least 32 random bytes for JWT_SECRET")
password_hash = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False)


def issue_token(db, user):
    now = int(time.time())
    sid = secrets.token_hex(24)
    expires = now + 3600
    token = jwt.encode({"sub": str(user.id), "jti": sid, "exp": expires, "iat": now},
                       SECRET, algorithm="HS256")
    db.exec(delete(LoginSession).where(LoginSession.expires <= now))
    db.add(LoginSession(id=sid, user_id=user.id, expires=expires))
    db.commit()
    return token


def current_session(credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
                    db: Session = Depends(get_db)):
    denied = HTTPException(401, "Please log in again.", headers={"WWW-Authenticate": "Bearer"})
    if not credentials:
        raise denied
    try:
        claims = jwt.decode(credentials.credentials, SECRET, algorithms=["HS256"],
                            options={"require": ["sub", "exp", "jti"]})
    except jwt.InvalidTokenError:
        raise denied
    login = db.get(LoginSession, claims["jti"])
    if not login or login.expires <= time.time() or str(login.user_id) != claims["sub"]:
        raise denied
    if not db.get(Users, login.user_id):
        raise denied
    return login
