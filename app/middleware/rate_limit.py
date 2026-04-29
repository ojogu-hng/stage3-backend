from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response, JSONResponse
from collections import defaultdict
from datetime import datetime, timedelta
from app.config import settings
import logging

logger = logging.getLogger("insighta")
logger.setLevel(logging.INFO)
file_handler = logging.FileHandler("requests.log")
file_handler.setFormatter(logging.Formatter("%(asctime)s - %(message)s"))
logger.addHandler(file_handler)


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.requests = defaultdict(list)
    
    async def dispatch(self, request: Request, call_next):
        client_ip = request.client.host
        now = datetime.utcnow()
        
        self.requests[client_ip] = [
            t for t in self.requests[client_ip]
            if now - t < timedelta(minutes=1)
        ]
        
        if len(self.requests[client_ip]) >= settings.rate_limit_per_minute:
            return JSONResponse(
                status_code=429,
                content={"status": "error", "message": "Rate limit exceeded"}
            )
        
        self.requests[client_ip].append(now)
        
        logger.info(f"{request.method} {request.url.path} - {client_ip}")
        
        response = await call_next(request)
        return response