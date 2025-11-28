from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from ..core.database import get_db
from ..models.site import Site, Scan, SiteStatus
from .schemas import ScanRequest, ScanResponse
from ..services.scan_service import run_full_scan
import logging
import json
import asyncio

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/public", tags=["Public"])

@router.post("/scan")
async def public_scan(
    scan_request: ScanRequest,
    db: Session = Depends(get_db)
):
    """Public endpoint to scan a website synchronously.
    
    Runs scan directly (not as background task) to work with Autoscale deployment.
    Uses streaming response to keep connection alive during long scans.
    """
    site = Site(
        url=scan_request.url,
        owner_id=None
    )
    db.add(site)
    db.commit()
    db.refresh(site)
    
    site.status = SiteStatus.SCANNING
    db.commit()
    
    site_id = site.id
    max_pages = scan_request.max_pages or 100
    
    async def run_scan_stream():
        yield json.dumps({"status": "started", "scan_id": site_id}) + "\n"
        
        try:
            await asyncio.get_event_loop().run_in_executor(
                None, run_full_scan, site_id, max_pages
            )
            yield json.dumps({"status": "completed", "scan_id": site_id}) + "\n"
        except Exception as e:
            logger.error(f"Scan failed: {e}")
            yield json.dumps({"status": "error", "scan_id": site_id, "error": str(e)}) + "\n"
    
    return StreamingResponse(
        run_scan_stream(),
        media_type="application/x-ndjson"
    )

@router.get("/results/{site_id}", response_model=ScanResponse)
def get_public_results(
    site_id: int,
    db: Session = Depends(get_db)
):
    """Get scan results without authentication"""
    site = db.query(Site).filter(Site.id == site_id).first()
    if not site:
        raise HTTPException(status_code=404, detail="Scan not found")
    
    scans = db.query(Scan).filter(Scan.site_id == site_id).order_by(Scan.scan_date.desc()).all()
    
    if not scans or len(scans) == 0:
        return ScanResponse(
            id=0,
            site_id=site_id,
            scan_date=site.created_at,
            overall_score=0,
            grade="F",
            development_score=0,
            design_score=0,
            content_score=0,
            seo_score=0,
            accessibility_score=0,
            performance_score=0,
            pages_scanned=0,
            issues_found=0,
            audit_results=[]
        )
    
    return scans[0]
