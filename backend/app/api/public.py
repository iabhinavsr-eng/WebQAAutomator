from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..core.database import get_db
from ..models.site import Site, Scan, SiteStatus
from .schemas import ScanRequest, ScanResponse
from ..services.scan_service import submit_scan, get_queue_status
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/public", tags=["Public"])

@router.post("/scan")
def public_scan(
    scan_request: ScanRequest,
    db: Session = Depends(get_db)
):
    """Public endpoint to scan a website without authentication.
    
    Uses ThreadPoolExecutor for non-blocking concurrent scans.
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
    
    result = submit_scan(site.id, scan_request.max_pages or 100)
    
    if result["status"] in ["rejected", "error"]:
        site.status = SiteStatus.FAILED
        db.commit()
        raise HTTPException(status_code=503, detail=result["message"])
    
    return {
        "status": "started",
        "message": f"Scan initiated for {scan_request.url}",
        "scan_id": site.id
    }

@router.get("/queue-status")
def queue_status():
    """Get current scan queue status"""
    return get_queue_status()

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
