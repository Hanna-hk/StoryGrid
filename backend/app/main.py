import os
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select

from app.database import STORAGE_DIR, SessionLocal, init_db
from app.models import Brand, Project
from app.routers import brands, campaign, discord_share, editions, meta, projects

from pathlib import Path
from fastapi.staticfiles import StaticFiles


def seed_defaults() -> None:
    """Give a fresh install one brand and one project so the first upload works."""
    with SessionLocal() as db:
        if db.scalar(select(func.count()).select_from(Brand)):
            return
        brand = Brand(
            name="Northlight Magazine",
            primary_color="#1B2230",
            secondary_color="#E9EEF3",
            accent_color="#0096C7",
            heading_font="Playfair Display",
            body_font="Source Sans 3",
            voice_notes="Precise, warm, and plain-spoken. Short sentences. No hype.",
        )
        db.add(brand)
        db.flush()
        db.add(Project(brand_id=brand.id, name="Winter Issues", description="Quarterly print run and its digital companions."))
        db.commit()


def _load_env() -> None:
    """Load settings from the repository .env when launched directly without run.sh or Docker."""
    if "pytest" in sys.modules:
        return
    env_file = Path(__file__).resolve().parents[2] / ".env"
    if not env_file.is_file():
        return
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if key:
            os.environ.setdefault(key, value.strip().strip("\"'"))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _load_env()
    init_db()
    seed_defaults()
    campaign.reset_stuck_jobs()
    yield


app = FastAPI(title="Content Hub", version="1.0.0", lifespan=lifespan)

origins = [
    item.strip()
    for item in os.environ.get("CONTENT_HUB_CORS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if item.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(meta.router)
app.include_router(brands.router)
app.include_router(projects.router)
app.include_router(editions.router)
app.include_router(campaign.router)
app.include_router(discord_share.router)
app.mount("/storage", StaticFiles(directory=STORAGE_DIR), name="storage")


# --- Single-container mode -------------------------------------------------------------------
# If the built website is present (the Docker image puts it in backend/static), this server serves it too,
# so one process and one port run the whole program. Without it (normal development) nothing changes.
from pathlib import Path  # noqa: E402

FRONTEND_DIR = Path(os.environ.get("CONTENT_HUB_FRONTEND", str(Path(__file__).resolve().parent.parent / "static")))
if (FRONTEND_DIR / "index.html").exists():

    @app.get("/{path:path}", include_in_schema=False)
    def website(path: str):
        if path.startswith(("api/", "storage/")) or path in {"api", "storage"}:
            return JSONResponse({"detail": "Not found."}, status_code=404)
        candidate = (FRONTEND_DIR / path).resolve()
        if path and candidate.is_file() and FRONTEND_DIR.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIR / "index.html")  # page routes such as /calendar are handled by the React app


dist_dir = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if dist_dir.exists():
    app.mount("/", StaticFiles(directory=str(dist_dir), html=True), name="frontend")
