from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.models import AuthSession, User
from app.schemas.schemas import LoginRequest, TokenResponse, UserCreate


def register_user(payload: UserCreate, db: Session) -> User:
    user = User(
        name=payload.name,
        email=str(payload.email),
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists.") from None
    db.refresh(user)
    return user


def authenticate_user(payload: LoginRequest, db: Session) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == str(payload.email)))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    token, token_id, expires_at = create_access_token(user.id)
    db.add(AuthSession(token_id=token_id, user_id=user.id, expires_at=expires_at))
    db.commit()
    return TokenResponse(access_token=token, expires_at=expires_at, user=user)


def revoke_session(auth_session: AuthSession, db: Session) -> None:
    auth_session.revoked_at = datetime.now(timezone.utc)
    db.add(auth_session)
    db.commit()
