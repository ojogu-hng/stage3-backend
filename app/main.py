from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import logging

from app.config import settings
from app.database import init_db
from app.routers import auth
from app.routers import profiles
from app.middleware.rate_limit import RateLimitMiddleware

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

app = FastAPI(title=settings.app_name, version=settings.app_version)

init_db()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(RateLimitMiddleware)

app.include_router(auth.router)
app.include_router(profiles.router)


@app.get("/")
async def root():
    return JSONResponse({"status": "success", "message": "Insighta Labs+ API"})


@app.get("/api/")
async def api_root():
    return JSONResponse({"status": "success", "message": "Insighta Labs+ API"})


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500, content={"status": "error", "message": "Internal server error"}
    )
