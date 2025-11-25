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

def get_cached_index_html() -> str:
    """Get cached index.html content"""
    global _cached_index_html
    if _cached_index_html is None:
        frontend_dist_path = Path(__file__).parent.parent / "frontend" / "dist"
        index_path = frontend_dist_path / "index.html"
        if index_path.exists():
            _cached_index_html = index_path.read_text()
        else:
            _cached_index_html = "<html><body><h1>WebQA Automator</h1><p>Frontend not built</p></body></html>"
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
frontend_dist_path = Path(__file__).parent.parent / "frontend" / "dist"
if frontend_dist_path.exists():
    app.mount("/assets", StaticFiles(directory=str(frontend_dist_path / "assets")), name="assets")
    
    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        # Serve index.html for all non-API routes (SPA fallback)
        file_path = frontend_dist_path / full_path
        if file_path.exists() and file_path.is_file():
            return FileResponse(file_path)
        else:
            # Fallback to cached index.html for SPA routing
            return HTMLResponse(content=get_cached_index_html(), status_code=200)

@app.on_event("startup")
async def startup_event():
    # Pre-cache the index.html on startup (fast operation)
    get_cached_index_html()
    # Note: Database initialization is now lazy (on first API request)
