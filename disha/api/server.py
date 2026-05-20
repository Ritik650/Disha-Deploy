"""
disha.api.server — production single-origin entrypoint.

Local dev runs the API (uvicorn disha.api.main:app) and the Vite dev server
separately, with Vite proxying /api → :8000.  In production there is no dev
server: this module wraps the existing API app so ONE process serves both:

  /api/*           → the full FastAPI app from disha.api.main (mount strips
                     the /api prefix, so /api/qini hits the existing /qini
                     route — and the frontend's BASE="/api" works unchanged)
  /  /rep  /rep/x  → the built React SPA (app/web/dist), with index.html
                     fallback for client-side routes

No modeling, no new endpoints — a thin composition layer for deployment.
Run:  uvicorn disha.api.server:root --host 0.0.0.0 --port $PORT
"""
from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from disha.api.main import app as api_app

log = logging.getLogger(__name__)

_ROOT = Path(__file__).resolve().parents[2]
_DIST = _ROOT / "app" / "web" / "dist"

root = FastAPI(
    title="Disha",
    description="Deadline-aware field-force co-pilot (single-origin deploy)",
    version="0.1.0",
)

# All API routes live under /api/*.  Mounting strips the prefix, so the
# existing routes (/health, /qini, /plan/{id}, …) are reached at
# /api/health, /api/qini, … — exactly what the frontend already calls.
root.mount("/api", api_app)


if _DIST.is_dir():
    # Hashed build assets (JS/CSS) served directly and cache-friendly.
    _ASSETS = _DIST / "assets"
    if _ASSETS.is_dir():
        root.mount("/assets", StaticFiles(directory=_ASSETS), name="assets")

    @root.get("/{full_path:path}")
    def spa(full_path: str):
        """Serve a real file from dist when it exists, else index.html so
        client-side routes (/, /rep, /rep/REP_0100) resolve in the SPA.

        Path-traversal guard: the resolved candidate must stay inside dist.
        """
        candidate = (_DIST / full_path).resolve()
        try:
            inside = candidate.is_relative_to(_DIST.resolve())
        except AttributeError:  # py<3.9 safety; this project is 3.13
            inside = str(candidate).startswith(str(_DIST.resolve()))
        if full_path and inside and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_DIST / "index.html")
else:
    log.warning("app/web/dist not found — frontend not built. API still served at /api/*.")

    @root.get("/")
    def _no_frontend():
        return JSONResponse(
            {
                "status": "api-only",
                "detail": "Frontend bundle (app/web/dist) not present in this image. "
                          "API is available under /api/  (e.g. /api/health, /api/qini).",
            }
        )
