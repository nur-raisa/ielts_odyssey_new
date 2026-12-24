from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from .config import PROJECT_DIR, settings
from .database import get_db
from .routers import (admin, auth, bookmarks, dashboard, mock_tests, performance, practice_tests, profile,
                      resources, staff, study_plans)
from .services.site import get_settings_dict

app = FastAPI(title="IELTS Odyssey API", version="1.0.0",
              description="REST API for the IELTS Odyssey learning platform. Log in with POST /api/auth/login, "
                          "then press **Authorize** and paste the access_token.")

app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=False,
                   allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    parts = []
    for e in exc.errors():
        field = ".".join(str(x) for x in e["loc"] if x not in ("body", "query", "path"))
        msg = e["msg"].removeprefix("Value error, ")
        parts.append(f"{field}: {msg}" if field else msg)
    return JSONResponse(status_code=422, content={"detail": "; ".join(parts) or "Invalid request"})


for r in (auth, profile, resources, bookmarks, practice_tests, mock_tests, performance, study_plans, dashboard,
          staff, admin):
    app.include_router(r.router, prefix="/api")


@app.get("/api/site", tags=["Site"])
def public_site(db: Session = Depends(get_db)):
    """Public, non-sensitive site settings used by the login page."""
    return get_settings_dict(db)


@app.get("/api/health", tags=["Site"])
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


FRONTEND_DIR = PROJECT_DIR / "frontend"
if settings.SERVE_FRONTEND and FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
