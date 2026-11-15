import os
from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.models import Base

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("CONTENT_HUB_DB", str(BASE_DIR / "content_hub.db")))
STORAGE_DIR = Path(os.environ.get("CONTENT_HUB_STORAGE", str(BASE_DIR / "storage")))

MAX_UPLOAD_BYTES = int(os.environ.get("CONTENT_HUB_MAX_UPLOAD_MB", "200")) * 1024 * 1024
MAX_LOGO_BYTES = 5 * 1024 * 1024


def ensure_dirs() -> None:
    for folder in (
        STORAGE_DIR,
        STORAGE_DIR / "uploads",
        STORAGE_DIR / "exports",
        STORAGE_DIR / "brands",
        STORAGE_DIR / "campaign",
    ):
        folder.mkdir(parents=True, exist_ok=True)


ensure_dirs()

engine = create_engine(
    f"sqlite:///{DB_PATH.as_posix()}",
    connect_args={"check_same_thread": False},
)


@event.listens_for(engine, "connect")
def _enable_foreign_keys(dbapi_connection, _record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")  # background AI jobs write while the UI reads
    cursor.execute("PRAGMA busy_timeout=10000")
    cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


# Columns added after the first release. create_all() does not alter existing tables,
# so an older content_hub.db gets these via ALTER TABLE on startup.
_ADDED_COLUMNS = {
    "brands": {"trademark": "VARCHAR(160) NOT NULL DEFAULT ''"},
    "campaigns": {"notice": "TEXT NOT NULL DEFAULT ''"},
    "source_pages": {"photos_json": "TEXT NOT NULL DEFAULT '[]'"},
    "post_ideas": {
        "image_source": "VARCHAR(16) NOT NULL DEFAULT 'article'",
        "image_prompt": "TEXT NOT NULL DEFAULT ''",
        "generated_json": "TEXT NOT NULL DEFAULT '[]'",
    },
    "social_posts": {"video_source": "VARCHAR(16) NOT NULL DEFAULT 'animated'"},
}


def _migrate() -> None:
    with engine.begin() as conn:
        for table, columns in _ADDED_COLUMNS.items():
            existing = {row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({table})")}
            for name, ddl in columns.items():
                if existing and name not in existing:
                    conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")


def init_db() -> None:
    ensure_dirs()
    Base.metadata.create_all(bind=engine)
    _migrate()


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def relative_storage(path: Path) -> str:
    return path.resolve().relative_to(STORAGE_DIR.resolve()).as_posix()


def public_url(relative: str | None) -> str | None:
    if not relative:
        return None
    return "/storage/" + relative.lstrip("/")
