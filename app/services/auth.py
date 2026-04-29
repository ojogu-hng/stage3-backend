import secrets
import hashlib
import base64
import urllib.parse
import httpx
import logging
from datetime import datetime, timedelta
from jose import jwt
from sqlalchemy.orm import Session
from app.config import settings
from app.models.user import User
from app.models.token import Token

logger = logging.getLogger(__name__)


def generate_code_verifier(length=32):
    return (
        base64.urlsafe_b64encode(secrets.token_bytes(length))
        .decode("utf-8")
        .rstrip("=")
    )


def generate_code_challenge(verifier):
    digest = hashlib.sha256(verifier.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest).decode("utf-8").rstrip("=")


def generate_state():
    return secrets.token_urlsafe(32)


def create_access_token(user: User) -> str:
    expire = datetime.utcnow() + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {
        "sub": user.id,
        "username": user.username,
        "role": user.role,
        "exp": expire,
        "type": "access",
    }
    return jwt.encode(
        payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
    )


def create_refresh_token(user: User, token_id: str) -> str:
    expire = datetime.utcnow() + timedelta(days=settings.refresh_token_expire_days)
    payload = {"sub": user.id, "token_id": token_id, "exp": expire, "type": "refresh"}
    return jwt.encode(
        payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
    )


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
    except jwt.JWTError:
        return None


def get_or_create_user(db: Session, github_data: dict) -> User:
    existing_user = (
        db.query(User).filter(User.github_id == str(github_data.get("id"))).first()
    )

    if existing_user:
        return existing_user

    user_count = db.query(User).count()

    new_user = User(
        github_id=str(github_data.get("id")),
        username=github_data.get("login"),
        email=github_data.get("email"),
        role="admin" if user_count == 0 else "analyst",
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


def exchange_code_for_token(code: str, code_verifier: str) -> dict:
    """Exchange authorization code for access token with PKCE"""
    token_url = "https://github.com/login/oauth/access_token"
    data = {
        "client_id": settings.github_client_id,
        "client_secret": settings.github_client_secret,
        "code": code,
        "redirect_uri": settings.github_redirect_uri,
        "code_verifier": code_verifier,
    }
    headers = {"Accept": "application/json"}

    logger.info(f"OAuth token exchange - redirect_uri: {settings.github_redirect_uri}")
    logger.info(f"OAuth token exchange - code_verifier length: {len(code_verifier)}")

    try:
        response = httpx.post(token_url, data=data, headers=headers, timeout=10)
        logger.info(f"GitHub response status: {response.status_code}")
        logger.info(f"GitHub response body: {response.text}")
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.error(f"Failed to exchange code for token: {str(e)}")
        raise Exception(f"Failed to exchange code for token: {str(e)}")


def get_github_user(access_token: str) -> dict:
    url = "https://api.github.com/user"
    headers = {"Authorization": f"Bearer {access_token}", "Accept": "application/json"}

    try:
        response = httpx.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        raise Exception(f"Failed to get GitHub user: {str(e)}")


def get_authorization_url(state: str, code_challenge: str) -> str:
    """Get GitHub OAuth authorization URL with PKCE"""
    params = {
        "client_id": settings.github_client_id,
        "redirect_uri": settings.github_redirect_uri,
        "scope": "read:user user:email",
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    return f"https://github.com/login/oauth/authorize?{urllib.parse.urlencode(params)}"


def save_token(
    db: Session, user_id: str, access_token: str, refresh_token: str
) -> Token:
    expires_at = datetime.utcnow() + timedelta(
        minutes=settings.access_token_expire_minutes
    )

    token = Token(
        user_id=user_id,
        access_token=access_token,
        refresh_token=refresh_token,
        expires_at=expires_at,
    )
    db.add(token)
    db.commit()
    db.refresh(token)
    return token


def get_user_by_email(db: Session, email: str) -> User:
    return db.query(User).filter(User.email == email).first()


def get_user_by_username(db: Session, username: str) -> User:
    return db.query(User).filter(User.username == username).first()
