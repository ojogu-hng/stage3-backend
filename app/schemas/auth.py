from pydantic import BaseModel, Field
from typing import Optional


class TokenRequest(BaseModel):
    grant_type: str = "authorization_code"
    code: str
    redirect_uri: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int


class OAuthState(BaseModel):
    state: str
    code_verifier: str


class UserResponse(BaseModel):
    id: str
    github_id: Optional[str] = None
    username: str
    email: Optional[str] = None
    role: str
    created_at: str

    class Config:
        from_attributes = True


class LoginResponse(BaseModel):
    authorization_url: str


class DevLoginRequest(BaseModel):
    code: str
    username: str


class RefreshRequest(BaseModel):
    refresh_token: str


class ErrorResponse(BaseModel):
    status: str = "error"
    message: str