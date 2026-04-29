# Insighta Labs+ Backend

FastAPI-based backend for the Insighta Labs+ platform - a secure access & multi-interface integration system.

## System Architecture

### Overview
```
┌─────────────────────────────────────────────────────────────────┐
│                     Insighta Labs+ Backend                      │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐ │
│  │   Auth      │  │  Profiles   │  │     Middleware          │ │
│  │   Routes    │  │   Routes    │  │  • Rate Limiting        │ │
│  │  /auth/*    │  │ /api/v1/*   │  │  • Request Logging     │ │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘ │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                    Services Layer                         │  │
│  │  • GitHub OAuth (PKCE)  • JWT Token Management           │  │
│  │  • External API Client  • Profile Classification         │  │
│  └──────────────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐ │
│  │  Database   │  │   Models    │  │      Schemas            │ │
│  │  SQLite     │  │  User,Token │  │  Pydantic Validation   │ │
│  │             │  │  Profile    │  │                         │ │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

### Technology Stack
- **Framework**: FastAPI
- **Database**: SQLite (existing Stage 2 profiles.db)
- **Authentication**: GitHub OAuth with PKCE
- **Tokens**: JWT (Access: 15 min, Refresh: 7 days)
- **Rate Limiting**: 100 requests/minute per IP

## Authentication Flow

### GitHub OAuth with PKCE

```
1. User clicks "Login with GitHub"
         ↓
2. Frontend → GET /auth/login
         ↓
3. Backend generates:
   - state (CSRF protection)
   - code_verifier (128 chars)
   - code_challenge (SHA256 of verifier, base64url)
         ↓
4. Backend returns: { "authorization_url": "https://github.com/login/oauth/authorize?...&code_challenge=..." }
         ↓
5. Frontend redirects to GitHub
         ↓
6. User authorizes on GitHub
         ↓
7. GitHub redirects to: {backend_url}/auth/callback?code=XXX&state=YYY
         ↓
8. Backend:
   - Validates state
   - Exchanges code + code_verifier for GitHub token
   - Fetches user info from GitHub
   - Creates JWT access + refresh tokens
   - Stores token in database
         ↓
9. Backend redirects to Frontend /callback with tokens
         ↓
10. Frontend stores tokens, redirects to /profiles
```

### Dev Login (PIN-based)
```
1. User enters username + PIN (default: 123456)
         ↓
2. Backend validates PIN
         ↓
3. First user → Admin role, Subsequent users → Analyst role
         ↓
4. Backend returns JWT tokens
```

## Token Handling Approach

### Access Token
- **Expiry**: 15 minutes
- **Contents**: user_id, username, role, expiry, type ("access")
- **Storage**: HTTP-only cookie (if enabled) or returned to client
- **Usage**: All authenticated API requests (Bearer token)

### Refresh Token
- **Expiry**: 7 days
- **Contents**: user_id, token_id, expiry, type ("refresh")
- **Storage**: HTTP-only cookie (if enabled) or returned to client
- **Usage**: `/auth/refresh` endpoint to get new access token

### Cookie Settings (Configurable)
```python
USE_SECURE_COOKIES = False    # Set True in production (HTTPS)
USE_HTTPONLY_COOKIES = True   # Prevents XSS token theft
SAMESITE = "lax"              # CSRF protection
```

## Role Enforcement Logic

### Roles
| Role    | Permissions |
|---------|-------------|
| **admin** | Full access: read, create, delete profiles, export CSV, view dashboard |
| **analyst** | Restricted: read profiles, export CSV, view dashboard (no create/delete) |

### Implementation
```python
def require_role(required_role: str):
    def role_checker(user: User = Depends(get_current_user)) -> User:
        if required_role == "admin" and user.role != "admin":
            raise HTTPException(status_code=403, detail="Admin access required")
        return user
    return role_checker

# Usage on endpoints:
@router.post("", user: User = Depends(require_role("admin")))
async def create_profile(...):
    # Only admins can create profiles
```

### Protected Endpoints
| Endpoint | Method | Required Role |
|----------|--------|----------------|
| `/api/v1/profiles` | POST | admin |
| `/api/v1/profiles/{id}` | DELETE | admin |
| `/api/v1/profiles` | GET | analyst, admin |
| `/api/v1/profiles/export/csv` | GET | analyst, admin |

## API Versioning & Pagination

### Versioning
All profile endpoints are under `/api/v1/` prefix for future compatibility.

### Pagination Shape
```json
{
  "status": "success",
  "count": 10,
  "page": 1,
  "limit": 10,
  "total": 150,
  "pages": 15,
  "data": [...]
}
```

### Query Parameters
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `page` | int | 1 | Page number |
| `limit` | int | 10 | Items per page (max 100) |
| `gender` | string | - | Filter: male/female |
| `country_id` | string | - | Filter by country code |
| `age_group` | string | - | Filter: young/middle/senior |
| `search` | string | - | Natural language search |
| `sort_by` | string | created_at | Sort: name/age/gender/created_at |
| `sort_order` | string | desc | Order: asc/desc |

## Rate Limiting

- **Limit**: 100 requests per minute per IP
- **Implementation**: Middleware in `app/middleware/rate_limit.py`
- **Response**: 429 status with error message

## Request Logging

- **File**: `requests.log` (created in backend directory)
- **Format**: `{timestamp} - {method} {path} - {client_ip}`
- **Implementation**: `RateLimitMiddleware`

## CSV Export

### Endpoint
```
GET /api/v1/profiles/export/csv
```

### Parameters
Same as list endpoint + filters.

### Response
```
id,name,gender,gender_probability,sample_size,age,age_group,country_id,country_probability,created_at
1,John Doe,male,0.95,1000,25,young,US,0.85,2026-01-01T00:00:00
```

## Natural Language Search

The search parameter supports partial matching:
```python
# Database query uses LIKE %search%
query = query.filter(func.lower(Profile.name).like(f"%{search.lower()}%"))
```

Example searches:
- "john" → matches "John Doe", "Johnson"
- "test" → matches "Testing", "Test"

## Setup & Installation

### Requirements
```bash
pip install -r requirements.txt
```

### Run Development Server
```bash
# Default port 8000
uvicorn app.main:app --reload

# Custom port
uvicorn app.main:app --port 8000 --host 0.0.0.0
```

### Environment Variables
| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | sqlite:///{stage2}/profiles.db | Database connection |
| `GITHUB_CLIENT_ID` | Ov23liWPyqzFDNkY0pK5 | GitHub OAuth App ID |
| `GITHUB_CLIENT_SECRET` | (provided) | GitHub OAuth Secret |
| `GITHUB_REDIRECT_URI` | {backend_url}/auth/callback | OAuth callback |
| `FRONTEND_URL` | https://...:5174 | Frontend for redirects |
| `JWT_SECRET_KEY` | (dev key) | Token signing key |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | 15 | Access token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | 7 | Refresh token lifetime |
| `RATE_LIMIT_PER_MINUTE` | 100 | Requests per minute |
| `DEV_PIN` | 123456 | Dev login PIN |

## Endpoints Summary

### Authentication
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/auth/login` | GET | Get GitHub OAuth URL |
| `/auth/callback` | GET | OAuth callback handler |
| `/auth/dev` | POST | Dev PIN login |
| `/auth/refresh` | POST | Refresh access token |
| `/auth/logout` | POST | Logout (clear cookies) |
| `/auth/me` | GET | Get current user |
| `/auth/csrf` | GET | Get CSRF token |

### Profiles (API v1)
| Endpoint | Method | Role | Description |
|----------|--------|------|-------------|
| `/api/v1/profiles` | GET | all | List profiles |
| `/api/v1/profiles` | POST | admin | Create profile |
| `/api/v1/profiles/{id}` | GET | all | Get single profile |
| `/api/v1/profiles/{id}` | DELETE | admin | Delete profile |
| `/api/v1/profiles/export/csv` | GET | all | Export CSV |

### Health
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | API health check |
| `/api/` | GET | API info |