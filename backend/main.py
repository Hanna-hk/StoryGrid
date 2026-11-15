"""Shim so both `uvicorn main:app` and `uvicorn app.main:app` work from backend/."""
from app.main import app  # noqa: F401
