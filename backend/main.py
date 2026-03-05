"""
Chordy - Open-Source Conversation Intelligence System
FastAPI Application Entry Point

Wires together all routes, middleware, and lifecycle events.
"""

import logging
import os
import sys
from contextlib import asynccontextmanager

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse

load_dotenv()

from config import get_settings

settings = get_settings()

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("chordy")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle."""
    # ── Startup ──────────────────────────────────────────────
    logger.info("🎙  Chordy is starting up...")
    logger.info(f"   → Environment : {settings.app_env}")
    logger.info(f"   → Whisper model: {settings.whisper_model_size}")
    logger.info(f"   → LLM model   : {settings.ollama_model}")
    logger.info(f"   → Database    : {settings.database_url[:50]}...")

    # Create directories
    os.makedirs(settings.upload_dir, exist_ok=True)
    os.makedirs(os.path.dirname(settings.faiss_index_path), exist_ok=True)

    # Initialize database tables
    try:
        from db.session import init_db
        await init_db()
        logger.info("   → Database    : ✅ tables created / verified")
    except Exception as e:
        logger.warning(f"   → Database    : ⚠️  {e}")
        logger.warning("     Database is not available. Some features will be limited.")

    # Check Ollama availability
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            resp = await client.get(f"{settings.ollama_base_url}/api/tags")
            if resp.status_code == 200:
                models = [m.get("name", "") for m in resp.json().get("models", [])]
                logger.info(f"   → Ollama      : ✅ connected ({len(models)} models)")
            else:
                logger.warning("   → Ollama      : ⚠️  connected but unexpected response")
    except Exception:
        logger.warning("   → Ollama      : ⚠️  not running. LLM analysis will fail.")
        logger.warning("     Start Ollama: ollama serve")

    logger.info("🚀 Chordy is ready!")
    logger.info(f"   API docs: http://{settings.app_host}:{settings.app_port}/docs")

    yield

    # ── Shutdown ─────────────────────────────────────────────
    logger.info("🛑 Chordy is shutting down...")
    try:
        from db.session import close_db
        await close_db()
    except Exception:
        pass
    logger.info("   Goodbye!")


# ── Create FastAPI App ──────────────────────────────────────────────

app = FastAPI(
    title="Chordy",
    description=(
        "🎙 **Open-Source Conversation Intelligence System**\n\n"
        "Speaker-aware transcription + voice fingerprinting + AI-powered conversation analysis.\n\n"
        "**Pipeline:**\n"
        "1. Upload audio → Whisper transcription\n"
        "2. ECAPA-TDNN speaker embeddings → KMeans clustering\n"
        "3. FAISS speaker matching across sessions\n"
        "4. Local LLM analysis (Ollama) → intent, emotion, topics, pain points, action items\n\n"
        "100% open-source. Runs entirely on your machine."
    ),
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── Middleware ──────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routes ──────────────────────────────────────────────────────────

from api.routes import audio, conversations, speakers, analysis, chat

app.include_router(audio.router, prefix="/api", tags=["Audio Upload"])
app.include_router(conversations.router, prefix="/api", tags=["Conversations"])
app.include_router(speakers.router, prefix="/api", tags=["Speakers"])
app.include_router(analysis.router, prefix="/api", tags=["Analysis"])
app.include_router(chat.router, prefix="/api", tags=["Chat"])

# ── Frontend Static Files ───────────────────────────────────────────

frontend_dir = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.isdir(frontend_dir):
    app.mount("/ui", StaticFiles(directory=frontend_dir, html=True), name="frontend")
    logger.info(f"   → Frontend UI available at /ui/")


# ── Health Endpoints ────────────────────────────────────────────────

@app.get("/", tags=["Health"], include_in_schema=False)
async def root():
    """Redirect to frontend UI."""
    return RedirectResponse(url="/ui/")


@app.get("/health", tags=["Health"])
async def health():
    """Detailed health check for all services."""
    from services.asr_service import asr_service
    from services.speaker_id_service import speaker_id_service
    from services.embedding_service import embedding_store

    # Check database
    db_ok = False
    try:
        from db.session import engine
        async with engine.connect() as conn:
            await conn.execute(
                __import__("sqlalchemy").text("SELECT 1")
            )
            db_ok = True
    except Exception:
        pass

    # Check Ollama
    ollama_ok = False
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            resp = await client.get(f"{settings.ollama_base_url}/api/tags")
            ollama_ok = resp.status_code == 200
    except Exception:
        pass

    services = {
        "api": True,
        "database": db_ok,
        "ollama": ollama_ok,
        "whisper_loaded": asr_service.is_loaded,
        "speaker_model_loaded": speaker_id_service.is_loaded,
        "faiss_speakers": embedding_store.get_speaker_count(),
    }

    overall = all([services["api"], services["database"], services["ollama"]])

    return {
        "status": "healthy" if overall else "degraded",
        "services": services,
    }


@app.get("/api/stats", tags=["Health"])
async def stats():
    """Get system statistics."""
    from services.embedding_service import embedding_store
    from sqlalchemy import select, func
    from db.session import async_session_factory
    from models.database import Conversation

    stats = {
        "known_speakers_in_faiss": embedding_store.get_speaker_count(),
    }

    try:
        async with async_session_factory() as db:
            result = await db.execute(select(func.count()).select_from(Conversation))
            stats["total_conversations"] = result.scalar() or 0

            result = await db.execute(
                select(func.count())
                .select_from(Conversation)
                .where(Conversation.status == "completed")
            )
            stats["completed_conversations"] = result.scalar() or 0

            result = await db.execute(
                select(func.count())
                .select_from(Conversation)
                .where(Conversation.status.in_(["uploaded", "transcribing", "analyzing"]))
            )
            stats["processing_conversations"] = result.scalar() or 0
    except Exception:
        stats["database"] = "unavailable"

    return stats


# ── Entry Point ─────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.app_env == "development",
        log_level=settings.log_level.lower(),
    )
