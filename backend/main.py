from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from app.core.database import init_db
from app.api import auth, sites, reports, visual_diff, public, newsletter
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
app.include_router(newsletter.router, prefix="/api/newsletter", tags=["newsletter"])

_cached_index_html: str = ""
_db_initialized: bool = False

logging.basicConfig(level=logging.INFO)

def find_frontend_dist() -> Path:
    """Find the frontend dist directory by checking multiple possible locations"""
    possible_paths = [
        Path(__file__).resolve().parent.parent / "frontend" / "dist",
        Path("/home/runner/workspace/frontend/dist"),
        Path("/home/runner/frontend/dist"),
        Path.cwd().parent / "frontend" / "dist",
        Path.cwd() / "frontend" / "dist",
        Path.cwd() / ".." / "frontend" / "dist",
    ]
    
    for path in possible_paths:
        resolved = path.resolve()
        logging.info(f"Checking for frontend at: {resolved}")
        if resolved.exists() and (resolved / "index.html").exists():
            logging.info(f"Found frontend at: {resolved}")
            return resolved
    
    logging.warning("Frontend dist not found in any expected location")
    logging.info(f"Current working directory: {Path.cwd()}")
    logging.info(f"__file__ location: {Path(__file__).resolve()}")
    return Path(__file__).resolve().parent.parent / "frontend" / "dist"

FRONTEND_DIST_PATH = find_frontend_dist()

def get_cached_index_html() -> str:
    """Get cached index.html content"""
    global _cached_index_html
    if not _cached_index_html:
        index_path = FRONTEND_DIST_PATH / "index.html"
        logging.info(f"Loading index.html from: {index_path}")
        if index_path.exists():
            _cached_index_html = index_path.read_text()
            logging.info(f"Loaded index.html ({len(_cached_index_html)} bytes)")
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

# Mount screenshots directory for serving captured screenshots
SCREENSHOTS_PATH = Path(__file__).resolve().parent / "screenshots"
SCREENSHOTS_PATH.mkdir(exist_ok=True)
logging.info(f"Mounting screenshots from {SCREENSHOTS_PATH}")
app.mount("/screenshots", StaticFiles(directory=str(SCREENSHOTS_PATH)), name="screenshots")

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
