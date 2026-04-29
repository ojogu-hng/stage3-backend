from fastapi import APIRouter, HTTPException, Depends, Response, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from datetime import datetime
import json
import urllib.parse
import logging

from app.database import get_db
from app.config import settings
from app.schemas.auth import DevLoginRequest, RefreshRequest, UserResponse
from app.models.user import User
from app.models.token import Token
from app.services.auth import (
    generate_state,
    generate_code_verifier,
    generate_code_challenge,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_or_create_user,
    exchange_code_for_token,
    get_github_user,
    get_authorization_url,
    save_token,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["authentication"])

oauth_states = {}


@router.get("/login")
async def login():
    """Returns GitHub OAuth authorization URL for frontend to redirect to (with PKCE)"""
    state = generate_state()
    code_verifier = generate_code_verifier()
    code_challenge = generate_code_challenge(code_verifier)

    logger.info(f"OAuth login - generated state: {state[:20]}...")
    logger.info(f"OAuth login - code_verifier length: {len(code_verifier)}")
    logger.info(f"OAuth login - code_challenge length: {len(code_challenge)}")

    oauth_states[state] = {
        "code_verifier": code_verifier,
        "created_at": datetime.utcnow(),
    }

    auth_url = get_authorization_url(state, code_challenge)
    logger.info(f"OAuth login - authorization_url generated")
    return {"authorization_url": auth_url}


@router.get("/callback")
async def callback(code: str, state: str, db: Session = Depends(get_db)):
    """GitHub OAuth callback - exchanges code for tokens then redirects to frontend"""
    logger.info(
        f"OAuth callback received - state: {state[:20]}... code: {code[:20]}..."
    )

    if state not in oauth_states:
        logger.error(
            f"Invalid state - state not found in oauth_states. Valid states: {list(oauth_states.keys())}"
        )
        raise HTTPException(status_code=400, detail="Invalid state")

    code_verifier = oauth_states.pop(state)["code_verifier"]
    logger.info(f"Found code_verifier for state, length: {len(code_verifier)}")

    try:
        logger.info("Exchanging code for token...")
        token_data = exchange_code_for_token(code, code_verifier)
        logger.info("Token exchange successful")
    except Exception as e:
        logger.error(f"Token exchange failed: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))

    access_token = token_data.get("access_token")
    if not access_token:
        raise HTTPException(status_code=400, detail="No access token returned")

    try:
        github_user = get_github_user(access_token)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    user = get_or_create_user(db, github_user)

    access_jwt = create_access_token(user)
    refresh_jwt = create_refresh_token(user, user.id)

    save_token(db, user.id, access_jwt, refresh_jwt)

    # Redirect to frontend callback with tokens
    user_data = user.to_dict()
    params = urllib.parse.urlencode(
        {
            "access_token": access_jwt,
            "refresh_token": refresh_jwt,
            "username": user_data["username"],
            "role": user_data["role"],
        }
    )

    frontend_callback_url = f"{settings.frontend_url}/callback?{params}"
    return RedirectResponse(url=frontend_callback_url, status_code=303)


@router.post("/dev")
async def dev_login(request: DevLoginRequest, db: Session = Depends(get_db)):
    """Dev login with PIN - for testing"""
    if request.code != settings.dev_pin:
        raise HTTPException(status_code=401, detail="Invalid PIN")

    user = db.query(User).filter(User.username == request.username).first()

    if not user:
        user_count = db.query(User).count()
        user = User(
            username=request.username, role="admin" if user_count == 0 else "analyst"
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    access_jwt = create_access_token(user)
    refresh_jwt = create_refresh_token(user, user.id)

    save_token(db, user.id, access_jwt, refresh_jwt)

    return {
        "status": "success",
        "access_token": access_jwt,
        "refresh_token": refresh_jwt,
        "user": UserResponse(**user.to_dict()),
    }


@router.post("/refresh")
async def refresh(
    request: RefreshRequest, response: Response, db: Session = Depends(get_db)
):
    """Refresh access token using refresh token"""
    payload = decode_token(request.refresh_token)

    if not payload or payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    user_id = payload.get("sub")
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    access_jwt = create_access_token(user)
    refresh_jwt = create_refresh_token(user, user.id)

    save_token(db, user.id, access_jwt, refresh_jwt)

    # Set HTTP-only cookies
    cookie_kwargs = {
        "httponly": settings.use_httponly_cookies,
        "samesite": "lax",
        "max_age": settings.access_token_expire_minutes * 60,
    }
    if settings.use_secure_cookies:
        cookie_kwargs["secure"] = True

    response.set_cookie("access_token", access_jwt, **cookie_kwargs)
    response.set_cookie(
        "refresh_token",
        refresh_jwt,
        max_age=settings.refresh_token_expire_days * 86400,
        **cookie_kwargs,
    )

    return {
        "status": "success",
        "access_token": access_jwt,
        "refresh_token": refresh_jwt,
    }


@router.post("/logout")
async def logout(response: Response):
    """Logout - clear HTTP-only cookies"""
    cookie_kwargs = {"httponly": settings.use_httponly_cookies, "samesite": "lax"}
    if settings.use_secure_cookies:
        cookie_kwargs["secure"] = True
    response.delete_cookie("access_token", **cookie_kwargs)
    response.delete_cookie("refresh_token", **cookie_kwargs)
    return {"status": "success", "message": "Logged out"}


@router.get("/csrf")
async def get_csrf_token():
    """Get CSRF token for protected requests"""
    import secrets

    csrf_token = secrets.token_urlsafe(32)
    return {"csrf_token": csrf_token}


@router.get("/me")
async def get_current_user(request: Request, db: Session = Depends(get_db)):
    """Get current authenticated user"""
    auth_header = request.headers.get("Authorization")

    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")

    token = auth_header.replace("Bearer ", "")
    payload = decode_token(token)

    if not payload or payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Invalid token")

    user_id = payload.get("sub")
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return UserResponse(**user.to_dict())
