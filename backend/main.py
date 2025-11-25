from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.core.database import init_db
from app.api import auth, sites, reports, visual_diff, public
import os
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

@app.get("/health")
def health_check():
    return {"status": "healthy"}

# Mount static files for production (built frontend)
frontend_dist_path = Path(__file__).parent.parent / "frontend" / "dist"
if frontend_dist_path.exists():
    app.mount("/assets", StaticFiles(directory=str(frontend_dist_path / "assets")), name="assets")
    
    @app.get("/")
    async def serve_root():
        """Root path - serves index.html for browser, returns 200 for health checks"""
        return FileResponse(frontend_dist_path / "index.html")
    
    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        # Serve index.html for all non-API routes (SPA fallback)
        file_path = frontend_dist_path / full_path
        if file_path.exists() and file_path.is_file():
            return FileResponse(file_path)
        else:
            # Fallback to index.html for SPA routing
            return FileResponse(frontend_dist_path / "index.html")

@app.on_event("startup")
async def startup_event():
    try:
        init_db()
    except Exception as e:
        import logging
        logging.warning(f"Database initialization warning: {e}")
