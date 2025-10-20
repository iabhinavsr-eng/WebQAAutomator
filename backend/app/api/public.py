from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..core.database import get_db
from ..models.site import Site, Scan
from .schemas import ScanRequest, ScanResponse
from ..services.scan_service import run_full_scan
from fastapi import BackgroundTasks

router = APIRouter(prefix="/public", tags=["Public"])

@router.post("/scan")
def public_scan(
    scan_request: ScanRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Public endpoint to scan a website without authentication"""
    # Create a site entry without owner (for public scans)
    site = Site(
        url=scan_request.url,
        owner_id=None  # Public scan has no owner
    )
    db.add(site)
    db.commit()
    db.refresh(site)
    
    from ..models.site import SiteStatus
    site.status = SiteStatus.SCANNING
    db.commit()
    
    # Start the scan in background
    background_tasks.add_task(run_full_scan, site.id, scan_request.max_pages or 100)
    
    return {
        "status": "started",
        "message": f"Scan initiated for {scan_request.url}",
        "scan_id": site.id
    }

@router.get("/results/{site_id}", response_model=ScanResponse)
def get_public_results(
    site_id: int,
    db: Session = Depends(get_db)
):
    """Get scan results without authentication"""
    site = db.query(Site).filter(Site.id == site_id).first()
    if not site:
        raise HTTPException(status_code=404, detail="Scan not found")
    
    # Get the latest scan for this site
    scans = db.query(Scan).filter(Scan.site_id == site_id).order_by(Scan.scan_date.desc()).all()
    
    if not scans or len(scans) == 0:
        # Return empty scan if not ready yet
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
