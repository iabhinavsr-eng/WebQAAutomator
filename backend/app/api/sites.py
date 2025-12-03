from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from ..core.database import get_db
from ..models.user import User
from ..models.site import Site, Scan
from .schemas import SiteCreate, SiteResponse, ScanRequest, ScanResponse, ScanStatus
from .deps import get_current_user
from ..services.scan_service import submit_scan

router = APIRouter(prefix="/sites", tags=["Sites"])

@router.get("", response_model=List[SiteResponse])
def get_sites(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get all sites"""
    sites = db.query(Site).offset(skip).limit(limit).all()
    return sites

@router.post("", response_model=SiteResponse)
def create_site(
    site_data: SiteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Add a new site"""
    new_site = Site(
        url=site_data.url,
        owner_id=current_user.id
    )
    db.add(new_site)
    db.commit()
    db.refresh(new_site)
    
    return new_site

@router.get("/{site_id}", response_model=SiteResponse)
def get_site(
    site_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get site by ID"""
    site = db.query(Site).filter(Site.id == site_id).first()
    if not site:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Site not found"
        )
    return site

@router.post("/scan", response_model=ScanStatus)
def scan_site(
    scan_request: ScanRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Trigger a new scan for a URL"""
    site = db.query(Site).filter(Site.url == scan_request.url).first()
    
    if not site:
        site = Site(
            url=scan_request.url,
            owner_id=current_user.id
        )
        db.add(site)
        db.commit()
        db.refresh(site)
    
    from ..models.site import SiteStatus
    site.status = SiteStatus.SCANNING
    db.commit()
    
    result = submit_scan(site.id, scan_request.max_pages or 400)
    
    if result["status"] in ["rejected", "error"]:
        site.status = SiteStatus.FAILED
        db.commit()
        raise HTTPException(status_code=503, detail=result["message"])
    
    return {
        "status": "started",
        "message": f"Scan initiated for {scan_request.url}"
    }

@router.get("/scans/{scan_id}", response_model=ScanResponse)
def get_scan_results(
    scan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get scan results by scan ID"""
    scan = db.query(Scan).filter(Scan.id == scan_id).first()
    if not scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scan not found"
        )
    return scan

@router.get("/{site_id}/results", response_model=List[ScanResponse])
def get_site_scans(
    site_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get all scans for a site"""
    site = db.query(Site).filter(Site.id == site_id).first()
    if not site:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Site not found"
        )
    
    return site.scans
