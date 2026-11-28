import hashlib
import secrets
from datetime import timedelta

import base58
from fastapi import HTTPException
from nacl.exceptions import BadSignatureError
from nacl.signing import VerifyKey
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import LoginSession, Nonce, User, utcnow


def wallet_bytes(wallet: str) -> bytes:
    try:
        raw = base58.b58decode(wallet)
    except ValueError as exc:
        raise HTTPException(422, "Invalid wallet address") from exc
    if len(raw) != 32:
        raise HTTPException(422, "Invalid wallet address")
    return raw


def create_challenge(db: Session, wallet: str, cluster: str, domain: str) -> tuple[str, str]:
    wallet_bytes(wallet)
    nonce = secrets.token_urlsafe(24)
    expiry = utcnow() + timedelta(minutes=5)
    message = f"{domain} wants you to sign in to StreamQuest\nWallet: {wallet}\nCluster: {cluster}\nNonce: {nonce}\nExpires: {expiry.isoformat()}"
    row = Nonce(wallet=wallet, challenge=message, expires_at=expiry)
    db.add(row)
    db.commit()
    return message, expiry.isoformat()


def verify_challenge(
    db: Session, wallet: str, message: str, signature: str, *, domain: str, cluster: str
) -> str:
    key = wallet_bytes(wallet)
    prefix = f"{domain} wants you to sign in to StreamQuest\nWallet: {wallet}\nCluster: {cluster}\nNonce: "
    if not message.startswith(prefix):
        raise HTTPException(401, "Challenge domain or cluster does not match this API")
    # Claim is consumed under a row lock to reject concurrent replay.
    nonce = db.scalar(
        select(Nonce).where(Nonce.wallet == wallet, Nonce.challenge == message).with_for_update()
    )
    if nonce is None or nonce.consumed_at is not None or nonce.expires_at <= utcnow():
        raise HTTPException(401, "Challenge invalid or expired")
    try:
        VerifyKey(key).verify(message.encode(), base58.b58decode(signature))
    except (BadSignatureError, ValueError) as exc:
        raise HTTPException(401, "Invalid signature") from exc
    nonce.consumed_at = utcnow()
    user = db.scalar(select(User).where(User.wallet == wallet))
    if user is None:
        user = User(wallet=wallet, role="viewer")
        db.add(user)
        db.flush()
    token = secrets.token_urlsafe(32)
    db.add(
        LoginSession(
            id=hashlib.sha256(token.encode()).hexdigest(),
            user_id=user.id,
            expires_at=utcnow() + timedelta(hours=12),
        )
    )
    db.commit()
    return token


def current_user(db: Session, token: str | None) -> User:
    if not token:
        raise HTTPException(401, "Login required")
    session = db.get(LoginSession, hashlib.sha256(token.encode()).hexdigest())
    if session is None or session.revoked_at is not None or session.expires_at <= utcnow():
        raise HTTPException(401, "Session expired")
    user = db.get(User, session.user_id)
    if user is None:
        raise HTTPException(401, "User unavailable")
    return user


def require_role(user: User, *roles: str):
    if user.role not in roles:
        raise HTTPException(403, "Role not permitted")
