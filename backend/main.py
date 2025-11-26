from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from app.core.database import init_db
from app.api import auth, sites, reports, visual_diff, public
import os
import logging
from pathlib import Path

app = FastAPI(
    title="WebQA Automator API",
    description="QA automation platform for website quality checks",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(public.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(sites.router, prefix="/api")
app.include_router(reports.router, prefix="/api")
app.include_router(visual_diff.router, prefix="/api")

_cached_index_html: str = None
_db_initialized: bool = False

FRONTEND_DIST_PATH = Path(__file__).resolve().parent.parent / "frontend" / "dist"

def get_cached_index_html() -> str:
    """Get cached index.html content"""
    global _cached_index_html
    if _cached_index_html is None:
        index_path = FRONTEND_DIST_PATH / "index.html"
        logging.info(f"Looking for index.html at: {index_path}")
        if index_path.exists():
            _cached_index_html = index_path.read_text()
            logging.info("Found and cached index.html")
        else:
            logging.warning(f"Frontend not found at {FRONTEND_DIST_PATH}")
            _cached_index_html = "<html><body><h1>WebQA Automator</h1><p>Frontend not built. Please run 'npm run build' first.</p></body></html>"
    return _cached_index_html

def ensure_db_initialized():
    """Lazy database initialization on first API request"""
    global _db_initialized
    if not _db_initialized:
        try:
            init_db()
            _db_initialized = True
        except Exception as e:
            logging.warning(f"Database initialization warning: {e}")

@app.get("/health")
def health_check():
    return {"status": "healthy"}

@app.get("/")
async def serve_root():
    """Root path - returns cached HTML instantly for fast health checks"""
    return HTMLResponse(content=get_cached_index_html(), status_code=200)

# Mount static files for production (built frontend)
if FRONTEND_DIST_PATH.exists():
    logging.info(f"Mounting static assets from {FRONTEND_DIST_PATH / 'assets'}")
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST_PATH / "assets")), name="assets")
    
    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        file_path = FRONTEND_DIST_PATH / full_path
        if file_path.exists() and file_path.is_file():
            return FileResponse(file_path)
        else:
            return HTMLResponse(content=get_cached_index_html(), status_code=200)
else:
    logging.warning(f"Frontend dist not found at {FRONTEND_DIST_PATH} - static assets will not be served")
    
    @app.get("/{full_path:path}")
    async def serve_frontend_fallback(full_path: str):
        return HTMLResponse(content=get_cached_index_html(), status_code=200)

@app.on_event("startup")
async def startup_event():
    # Pre-cache the index.html on startup (fast operation)
    get_cached_index_html()
    # Note: Database initialization is now lazy (on first API request)
