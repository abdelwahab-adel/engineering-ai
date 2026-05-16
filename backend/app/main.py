from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from contextlib import asynccontextmanager

from app.api import chat, upload, projects, auth
from app.core.config import settings
from app.core.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="Engineering AI Copilot",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router,     prefix="/api/auth",     tags=["auth"])
app.include_router(chat.router,     prefix="/api/chat",     tags=["chat"])
app.include_router(upload.router,   prefix="/api/upload",   tags=["upload"])
app.include_router(projects.router, prefix="/api/projects", tags=["projects"])


@app.get("/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}
