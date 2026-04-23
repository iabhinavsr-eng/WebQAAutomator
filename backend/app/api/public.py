from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from urllib.parse import urlparse
from ..core.database import get_db
from ..models.site import Site, Scan, SiteStatus, VisualAsset
from .schemas import ScanRequest, ScanResponse, ChatRequest
from ..services.scan_service import submit_scan, get_queue_status, get_scan_progress
from ..services.chat_service import ScanChatService
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/public", tags=["Public"])

def classify_url_by_pattern(url: str, base_url: str) -> dict:
    """Classify URL based on common patterns"""
    parsed = urlparse(url)
    path = parsed.path.lower()
    
    # Service area patterns
    service_area_patterns = ['/service-area', '/service_area', '/location', '/areas', '/serving', '/cities']
    for pattern in service_area_patterns:
        if pattern in path:
            return {'nav_type': 'service_area', 'parent': None}
    
    # Service patterns
    service_patterns = ['/services/', '/service/', '/pages/']
    for pattern in service_patterns:
        if pattern in path:
            return {'nav_type': 'service_subpage', 'parent': 'services'}
    
    # Blog patterns
    blog_patterns = ['/blog', '/news', '/articles', '/posts']
    for pattern in blog_patterns:
        if pattern in path:
            return {'nav_type': 'other', 'parent': 'blog'}
    
    # Main nav - homepage or top-level pages
    if not path or path == '/' or path.count('/') <= 1:
        return {'nav_type': 'main_nav', 'parent': None}
    
    return {'nav_type': 'other', 'parent': None}

def url_to_display_name(url: str) -> str:
    """Convert URL to display name"""
    parsed = urlparse(url)
    path = parsed.path.strip('/')
    if not path:
        return 'Home'
    last_segment = path.split('/')[-1]
    name = last_segment.replace('-', ' ').replace('_', ' ')
    return name.title()

def _normalize_url(url: str) -> str:
    return url.rstrip('/').split('#')[0].split('?')[0] if url else url

def _is_homepage(url: str, base_url: str) -> bool:
    return _normalize_url(url) == _normalize_url(base_url)

def group_results_by_navigation(results: list, base_url: str) -> dict:
    """Group audit results by navigation structure using persisted nav_type or URL patterns"""
    grouped = {
        'main_nav': [],
        'services': [],
        'service_areas': [],
        'other': [],
        'summary': {
            'main_nav_count': 0,
            'services_count': 0,
            'service_areas_count': 0,
            'other_count': 0
        }
    }
    
    pages_with_issues = {}
    for result in results:
        page_url = result.get('page_url', '')
        if not page_url:
            continue
        normalized = _normalize_url(page_url)
        if normalized not in pages_with_issues:
            pages_with_issues[normalized] = {'issues': [], 'nav_type': None}
        pages_with_issues[normalized]['issues'].append(result)
        if result.get('nav_type'):
            pages_with_issues[normalized]['nav_type'] = result.get('nav_type')
    
    for page_url, data in pages_with_issues.items():
        issues = data['issues']
        nav_type = data['nav_type']
        
        if _is_homepage(page_url, base_url):
            nav_type = 'main_nav'
        elif not nav_type:
            classification = classify_url_by_pattern(page_url, base_url)
            nav_type = classification['nav_type']
        
        page_entry = {
            'url': page_url,
            'display_name': url_to_display_name(page_url),
            'issues': issues,
            'issue_count': len(issues)
        }
        
        if nav_type == 'main_nav':
            grouped['main_nav'].append(page_entry)
            grouped['summary']['main_nav_count'] += 1
        elif nav_type == 'service_subpage':
            grouped['services'].append(page_entry)
            grouped['summary']['services_count'] += 1
        elif nav_type == 'service_area':
            grouped['service_areas'].append(page_entry)
            grouped['summary']['service_areas_count'] += 1
        else:
            grouped['other'].append(page_entry)
            grouped['summary']['other_count'] += 1
    
    for key in ['main_nav', 'services', 'service_areas']:
        grouped[key].sort(key=lambda x: x.get('display_name', ''))
    
    return grouped

@router.post("/scan")
def public_scan(
    scan_request: ScanRequest,
    db: Session = Depends(get_db)
):
    """Public endpoint to scan a website without authentication.
    
    Uses ThreadPoolExecutor for non-blocking concurrent scans.
    """
    # Normalize URL: strip whitespace and ensure no trailing space
    clean_url = scan_request.url.strip()
    if not clean_url.endswith('/'):
        clean_url = clean_url + '/'
    
    site = Site(
        url=clean_url,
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

@router.get("/results/{site_id}")
def get_public_results(
    site_id: int,
    db: Session = Depends(get_db)
):
    """Get scan results without authentication"""
    no_cache_headers = {
        "Cache-Control": "no-cache, no-store, must-revalidate",
        "Pragma": "no-cache",
        "Expires": "0"
    }
    
    site = db.query(Site).filter(Site.id == site_id).first()
    if not site:
        raise HTTPException(status_code=404, detail="Scan not found")
    
    if site.status == SiteStatus.FAILED:
        latest_failed = db.query(Scan).filter(Scan.site_id == site_id).order_by(Scan.scan_date.desc()).first()
        err_msg = latest_failed.error_message if latest_failed else None
        return JSONResponse(content={
            "status": "failed",
            "overall_score": -1,
            "pages_scanned": 0,
            "issues_found": 0,
            "error_message": err_msg or "The scan could not be completed. Please verify the URL and try again."
        }, headers=no_cache_headers)
    
    if site.status == SiteStatus.SCANNING:
        progress = get_scan_progress(site_id)
        return JSONResponse(content={
            "status": "scanning",
            "overall_score": 0,
            "pages_scanned": 0,
            "issues_found": 0,
            "progress": progress
        }, headers=no_cache_headers)
    
    scans = db.query(Scan).filter(Scan.site_id == site_id).order_by(Scan.scan_date.desc()).all()
    
    if not scans or len(scans) == 0:
        return JSONResponse(content={
            "status": "completed",
            "id": 0,
            "site_id": site_id,
            "scan_date": site.created_at.isoformat(),
            "overall_score": 0,
            "grade": "F",
            "development_score": 0,
            "design_score": 0,
            "content_score": 0,
            "seo_score": 0,
            "accessibility_score": 0,
            "performance_score": 0,
            "pages_scanned": 0,
            "issues_found": 0,
            "audit_results": []
        }, headers=no_cache_headers)
    
    scan = scans[0]
    
    # Build flat audit results list
    audit_results = []
    for r in scan.audit_results:
        result = {
            "id": r.id,
            "category": r.category.value if r.category else None,
            "check_name": r.check_name,
            "status": r.status.value if r.status else None,
            "severity": r.severity.value if r.severity else None,
            "page_url": r.page_url,
            "nav_type": r.nav_type if r.nav_type else None,
            "details": r.details,
            "image_src": r.image_src,
            "timestamp": r.timestamp.isoformat() if r.timestamp else None
        }
        
        if r.check_name == 'Page SEO Metadata':
            result['meta_title'] = r.viewport or ''
            result['meta_description'] = r.media_type or ''
        elif r.check_name == 'Poor Quality Alt Text':
            result['current_text'] = r.viewport or ''
            result['suggested_text'] = r.media_type or ''
        elif r.check_name == 'Spelling Errors':
            result['misspelled_word'] = r.viewport or ''
            result['correct_word'] = r.media_type or ''
        
        audit_results.append(result)
    
    # Group results by navigation structure
    grouped_results = group_results_by_navigation(audit_results, site.url)
    
    visual_assets = db.query(VisualAsset).filter(VisualAsset.scan_id == scan.id).all()
    screenshots = []
    for asset in visual_assets:
        browser = "Unknown"
        platform = "Unknown"
        source = "unknown"
        if asset.analysis_result:
            parts = asset.analysis_result.split('|')
            for part in parts:
                if part.startswith('browser:'):
                    browser = part.replace('browser:', '')
                elif part.startswith('platform:'):
                    platform = part.replace('platform:', '')
                elif part.startswith('source:'):
                    source = part.replace('source:', '')
        
        screenshots.append({
            "id": asset.id,
            "viewport": asset.viewport,
            "browser": browser,
            "platform": platform,
            "source": source,
            "url": asset.file_path,
            "page_url": asset.page_url,
            "asset_type": asset.asset_type
        })
    
    return JSONResponse(content={
        "status": "completed",
        "id": scan.id,
        "site_id": scan.site_id,
        "scan_date": scan.scan_date.isoformat() if scan.scan_date else None,
        "overall_score": scan.overall_score,
        "grade": scan.grade,
        "development_score": scan.development_score,
        "design_score": scan.design_score,
        "content_score": scan.content_score,
        "seo_score": scan.seo_score,
        "accessibility_score": scan.accessibility_score,
        "performance_score": scan.performance_score,
        "pages_scanned": scan.pages_scanned,
        "issues_found": scan.issues_found,
        "audit_results": audit_results,
        "grouped_results": grouped_results,
        "screenshots": screenshots
    }, headers=no_cache_headers)

@router.post("/chat")
def scan_chat(
    chat_request: ChatRequest,
    db: Session = Depends(get_db)
):
    try:
        chat_service = ScanChatService()
        response = chat_service.chat(
            scan_id=chat_request.scan_id,
            message=chat_request.message,
            conversation_history=chat_request.conversation_history,
            db=db
        )
        return {"response": response}
    except ValueError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.error(f"Chat error: {e}")
        raise HTTPException(status_code=500, detail="Chat service unavailable")
