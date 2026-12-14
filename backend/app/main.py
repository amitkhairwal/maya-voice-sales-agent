"""FastAPI entry point.  Run:  uvicorn app.main:app --reload --port 8000"""
import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .agent import AppContext
from .call_ws import router as call_router
from .config import settings
from .db import create_pool
from .embeddings import embed_sync
from .llm import GroqClient
from .routers.dashboard import router as dashboard_router
from .routers.test_chat import router as test_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("maya")


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool = await create_pool(settings.database_url)
    http = httpx.AsyncClient()
    groq = GroqClient(http, settings.groq_api_key, settings.groq_model, settings.groq_fallback_model,
                      [m.strip() for m in settings.groq_extra_models.split(",") if m.strip()])
    app.state.ctx = AppContext(pool=pool, http=http, groq=groq, settings=settings)
    # Load the embedding model now, so the first caller does not wait for it.
    await asyncio.to_thread(embed_sync, ["warm up"])
    # A fresh hosted database (Render + Neon) starts empty: fill it once with the demo data.
    if not await pool.fetchval("SELECT count(*) FROM projects"):
        from seed import seed_all
        log.info("Database is empty, seeding demo data...")
        log.info(await seed_all(pool))
    for key, value in (("DEEPGRAM_API_KEY", settings.deepgram_api_key), ("GROQ_API_KEY", settings.groq_api_key)):
        if not value:
            log.warning("%s is not set: voice calls will not work until you add it to .env", key)
    yield
    await http.aclose()
    await pool.close()


app = FastAPI(title="Maya voice agent", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=settings.cors_origins.split(","), allow_methods=["*"], allow_headers=["*"]
)
app.include_router(dashboard_router)
app.include_router(test_router)
app.include_router(call_router)


@app.get("/api/health")
async def health():
    return {"ok": True}


# Serve the built React app (npm run build) from the same server, for deployment.
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}")
    async def spa(path: str):
        file = DIST / path
        if path and file.is_file() and DIST in file.resolve().parents:
            return FileResponse(file)
        return FileResponse(DIST / "index.html")
