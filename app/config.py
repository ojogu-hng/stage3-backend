# Insighta Labs+ Backend Configuration

import os
from pathlib import Path

BASE_DIR = Path(__file__).parent
# Point to the existing stage2 profiles.db
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///" + str(Path(__file__).parent.parent.parent / "stage2" / "profiles.db"),
)

APP_NAME = "Insighta Labs+"
APP_VERSION = "1.0.0"

GITHUB_CLIENT_ID = os.getenv("GITHUB_CLIENT_ID", "Ov23liWPyqzFDNkY0pK5")
GITHUB_CLIENT_SECRET = os.getenv(
    "GITHUB_CLIENT_SECRET", "cfaad669b50804991079ac9246b3e3d89c108d78"
)
GITHUB_REDIRECT_URI = os.getenv(
    "GITHUB_REDIRECT_URI", "https://4mlncfwr-8000.uks1.devtunnels.ms/auth/callback"
)

FRONTEND_URL = os.getenv("FRONTEND_URL", "https://4mlncfwr-5174.uks1.devtunnels.ms")

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "insighta-secret-key-change-in-production")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 15
REFRESH_TOKEN_EXPIRE_DAYS = 7

RATE_LIMIT_PER_MINUTE = 100
DEV_PIN = os.getenv("DEV_PIN", "123456")

# Cookie settings
USE_SECURE_COOKIES = os.getenv("USE_SECURE_COOKIES", "false").lower() == "true"
USE_HTTPONLY_COOKIES = os.getenv("USE_HTTPONLY_COOKIES", "true").lower() == "true"


class Settings:
    Database_URL = DATABASE_URL
    app_name = APP_NAME
    app_version = APP_VERSION
    github_client_id = GITHUB_CLIENT_ID
    github_client_secret = GITHUB_CLIENT_SECRET
    github_redirect_uri = GITHUB_REDIRECT_URI
    frontend_url = FRONTEND_URL
    jwt_secret_key = JWT_SECRET_KEY
    jwt_algorithm = JWT_ALGORITHM
    access_token_expire_minutes = ACCESS_TOKEN_EXPIRE_MINUTES
    refresh_token_expire_days = REFRESH_TOKEN_EXPIRE_DAYS
    rate_limit_per_minute = RATE_LIMIT_PER_MINUTE
    dev_pin = DEV_PIN
    use_secure_cookies = USE_SECURE_COOKIES
    use_httponly_cookies = USE_HTTPONLY_COOKIES


settings = Settings()
