import asyncio
import time
import os
import socket
from urllib.parse import urlparse
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
import aiohttp
from sqlalchemy.orm import Session
from sqlalchemy.exc import OperationalError
from sqlalchemy import text
from ..core.database import SessionLocal
from ..models.site import Site, Scan, AuditResult, SiteStatus, VisualAsset
from .crawler_service import CrawlerService
from .accessibility_service import AccessibilityService
from .performance_service import PerformanceService
from .screenshot_service import capture_all_screenshots
from .report_service import ReportService
import logging

REPORTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "reports")
os.makedirs(REPORTS_DIR, exist_ok=True)


async def probe_url_reachable(url: str, timeout_seconds: int = 45) -> tuple[bool, str]:
    """Quick reachability probe. Returns (is_reachable, error_message)."""
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        return False, "Invalid URL format. Please include https:// at the start."

    try:
        socket.gethostbyname(parsed.hostname)
    except (socket.gaierror, TypeError) as e:
        return False, f"DNS lookup failed: we can't resolve {parsed.hostname}. Please check the URL is correct."

    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36", "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8", "Accept-Language": "en-US,en;q=0.9"
    }
    try:
        timeout = aiohttp.ClientTimeout(total=timeout_seconds, connect=10)
        async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
            try:
                async with session.head(url, allow_redirects=True) as resp:
                    if resp.status < 400 or resp.status in (403, 405):
                        return True, ""
            except (aiohttp.ClientError, asyncio.TimeoutError):
                pass
            async with session.get(url, allow_redirects=True) as resp:
                if resp.status >= 500:
                    return False, f"The site returned HTTP {resp.status}. It may be blocking automated scanners or temporarily down."
                return True, ""
    except asyncio.TimeoutError:
        return False, f"The site didn't respond within {timeout_seconds} seconds. It may be blocking our scanner, very slow, or temporarily unreachable."
    except aiohttp.ClientSSLError as e:
        return False, f"SSL/TLS error connecting to the site: {str(e)[:120]}"
    except aiohttp.ClientConnectorError as e:
        return False, f"Couldn't connect to the site: {str(e)[:120]}"
    except Exception as e:
        return False, f"Unable to reach the site: {str(e)[:120]}"

logger = logging.getLogger(__name__)

scan_executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="scan_worker")

MAX_QUEUE_SIZE = 10
_active_scans = 0
_scans_lock = __import__('threading').Lock()

_scan_progress = {}
_progress_lock = __import__('threading').Lock()

def update_scan_progress(site_id: int, pages_crawled: int, total_pages: int, phase: str = "crawling"):
    with _progress_lock:
        _scan_progress[site_id] = {
            "pages_crawled": pages_crawled,
            "total_pages": total_pages,
            "phase": phase
        }

def get_scan_progress(site_id: int) -> dict:
    with _progress_lock:
        return _scan_progress.get(site_id, {"pages_crawled": 0, "total_pages": 0, "phase": "starting"})

def clear_scan_progress(site_id: int):
    with _progress_lock:
        _scan_progress.pop(site_id, None)

def get_queue_status():
    """Get current scan queue status"""
    with _scans_lock:
        return {
            "active_scans": _active_scans,
            "max_concurrent": 3,
            "queue_available": _active_scans < MAX_QUEUE_SIZE
        }

def submit_scan(site_id: int, max_pages: int = 100) -> dict:
    """Submit a scan to the thread pool executor.
    
    Returns dict with status and message.
    """
    global _active_scans
    
    with _scans_lock:
        if _active_scans >= MAX_QUEUE_SIZE:
            logger.warning(f"Scan queue full ({_active_scans} active), rejecting scan for site {site_id}")
            return {
                "status": "rejected",
                "message": "Server is busy. Please try again in a few minutes.",
                "queue_size": _active_scans
            }
        _active_scans += 1
        logger.info(f"Submitting scan for site {site_id} (active scans: {_active_scans})")
    
    def wrapped_scan():
        global _active_scans
        start_time = time.time()
        try:
            logger.info(f"Starting scan for site {site_id}")
            run_full_scan(site_id, max_pages)
            duration = time.time() - start_time
            logger.info(f"Completed scan for site {site_id} in {duration:.1f}s")
        finally:
            with _scans_lock:
                _active_scans -= 1
                logger.info(f"Scan finished for site {site_id} (active scans: {_active_scans})")
    
    try:
        scan_executor.submit(wrapped_scan)
    except Exception as e:
        with _scans_lock:
            _active_scans -= 1
        logger.error(f"Failed to submit scan for site {site_id}: {e}")
        return {
            "status": "error",
            "message": "Failed to start scan. Please try again.",
            "queue_size": _active_scans
        }
    
    return {
        "status": "started",
        "message": "Scan submitted successfully",
        "queue_size": _active_scans
    }

def calculate_grade(score: float) -> str:
    """Convert numeric score to letter grade"""
    if score >= 90:
        return "A"
    elif score >= 80:
        return "B"
    elif score >= 70:
        return "C"
    elif score >= 60:
        return "D"
    else:
        return "F"

def get_db_with_retry(max_retries=5, delay=2):
    """Get database session with retry logic for Neon cold starts"""
    for attempt in range(max_retries):
        try:
            db = SessionLocal()
            db.execute(text("SELECT 1"))
            return db
        except OperationalError as e:
            if attempt < max_retries - 1:
                logger.warning(f"Database connection attempt {attempt + 1} failed, retrying in {delay}s...")
                time.sleep(delay)
                delay *= 1.5
            else:
                raise e
    return None

def run_full_scan(site_id: int, max_pages: int = 100):
    """Run complete scan for a site (runs in background)"""
    site = None
    db = None
    scan_id = None
    site_url = None
    
    try:
        db = get_db_with_retry()
        if not db:
            logger.error(f"Could not connect to database for scan {site_id}")
            return
        
        site = db.query(Site).filter(Site.id == site_id).first()
        if not site:
            logger.error(f"Site {site_id} not found")
            return
        
        site_url = site.url
        scan = Scan(site_id=site_id)
        db.add(scan)
        db.commit()
        db.refresh(scan)
        scan_id = scan.id
        
        db.close()
        db = None
        
        update_scan_progress(site_id, 0, 0, "checking")
        is_reachable, probe_err = asyncio.run(probe_url_reachable(site_url))
        if not is_reachable:
            logger.warning(f"Site {site_id} unreachable: {probe_err}")
            db = get_db_with_retry()
            if db:
                site_obj = db.query(Site).filter(Site.id == site_id).first()
                scan_obj = db.query(Scan).filter(Scan.id == scan_id).first()
                if site_obj:
                    site_obj.status = SiteStatus.FAILED
                if scan_obj:
                    scan_obj.error_message = probe_err
                    scan_obj.overall_score = -1
                    scan_obj.grade = "F"
                db.commit()
                db.close()
                db = None
            clear_scan_progress(site_id)
            return
        
        def on_progress(pages_crawled, total_pages, phase):
            update_scan_progress(site_id, pages_crawled, total_pages, phase)

        crawler = CrawlerService(site_url, max_pages, progress_callback=on_progress)
        update_scan_progress(site_id, 0, 0, "starting")
        asyncio.run(crawler.crawl())
        
        update_scan_progress(site_id, crawler.pages_crawled, crawler.pages_crawled, "scoring")
        
        crawler_results = crawler.get_results()
        page_metadata = crawler.get_page_metadata()
        pages_crawled = crawler.pages_crawled
        development_score = crawler.get_category_score('development')
        design_score = crawler.get_category_score('design')
        content_score = crawler.get_category_score('content')
        seo_score = crawler.get_category_score('seo')
        
        accessibility_service = AccessibilityService()
        accessibility_score = accessibility_service.check_url(site_url)
        
        performance_service = PerformanceService()
        performance_score = performance_service.check_url(site_url)
        
        logger.info(f"Capturing screenshots for site {site_id}")
        try:
            screenshot_results = asyncio.run(capture_all_screenshots(site_url, timeout=45))
            logger.info(f"Captured {len(screenshot_results)} screenshots for site {site_id}")
        except Exception as e:
            logger.error(f"Screenshot capture failed for site {site_id}: {e}")
            screenshot_results = []
        
        db = get_db_with_retry()
        if not db:
            logger.error(f"Could not reconnect to database after crawl for scan {site_id}")
            return
        
        scan = db.query(Scan).filter(Scan.id == scan_id).first()
        site = db.query(Site).filter(Site.id == site_id).first()
        
        if not scan or not site:
            logger.error(f"Scan or site not found after crawl for site {site_id}")
            return
        
        for result in crawler_results:
            page_url = result.get('page_url')
            nav_type_str = None
            if page_url and page_url in page_metadata:
                nav_type_str = page_metadata[page_url].get('nav_type')
            
            audit_result = AuditResult(
                scan_id=scan.id,
                category=result['category'],
                check_name=result['check_name'],
                status=result['status'],
                severity=result['severity'],
                page_url=page_url,
                nav_type=nav_type_str,
                details=result.get('details'),
                image_src=result.get('image_src'),
                viewport=result.get('meta_title'),
                media_type=result.get('meta_description'),
                ai_confidence=None
            )
            
            if result.get('current_text') or result.get('suggested_text'):
                audit_result.viewport = result.get('current_text', '')
                audit_result.media_type = result.get('suggested_text', '')
            
            if result.get('misspelled_word') or result.get('correct_word'):
                audit_result.viewport = result.get('misspelled_word', '')
                audit_result.media_type = result.get('correct_word', '')
            
            db.add(audit_result)
        
        for ss in screenshot_results:
            visual_asset = VisualAsset(
                scan_id=scan.id,
                page_url=ss.get('page_url', site_url),
                asset_type=ss.get('asset_type', 'screenshot'),
                viewport=ss.get('viewport', 'unknown'),
                file_path=ss.get('file_path'),
                analysis_result=f"browser:{ss.get('browser', 'Unknown')}|platform:{ss.get('platform', 'Unknown')}|source:{ss.get('source', 'unknown')}"
            )
            db.add(visual_asset)
        
        scan.pages_scanned = pages_crawled
        scan.development_score = development_score
        scan.design_score = design_score
        scan.content_score = content_score
        scan.seo_score = seo_score
        scan.accessibility_score = accessibility_score
        scan.performance_score = performance_score
        
        category_scores = [
            scan.development_score,
            scan.design_score,
            scan.content_score,
            scan.seo_score,
            scan.accessibility_score,
            scan.performance_score
        ]
        scan.overall_score = sum(category_scores) / len(category_scores)
        scan.grade = calculate_grade(scan.overall_score)
        
        db.commit()
        
        scan.issues_found = db.query(AuditResult).filter(
            AuditResult.scan_id == scan.id,
            AuditResult.status.in_(['fail', 'warning'])
        ).count()
        
        site.last_scanned = datetime.utcnow()
        site.qa_score = scan.overall_score
        
        if scan.overall_score >= 90:
            site.status = SiteStatus.PASSED_QA
        elif scan.issues_found > 0:
            site.status = SiteStatus.PENDING_FIX
        else:
            site.status = SiteStatus.PENDING_FIX
        
        db.commit()

        try:
            scan_data = {
                'scan_date': scan.scan_date.strftime('%Y-%m-%d %H:%M:%S') if scan.scan_date else 'N/A',
                'overall_score': scan.overall_score,
                'grade': scan.grade,
                'pages_scanned': scan.pages_scanned,
                'issues_found': scan.issues_found,
                'development_score': scan.development_score,
                'design_score': scan.design_score,
                'content_score': scan.content_score,
                'seo_score': scan.seo_score,
                'accessibility_score': scan.accessibility_score,
                'performance_score': scan.performance_score,
                'audit_results': [
                    {
                        'category': r.category.value,
                        'check_name': r.check_name,
                        'status': r.status.value,
                        'severity': r.severity.value,
                        'details': r.details,
                    }
                    for r in scan.audit_results
                ]
            }
            report_service = ReportService()
            qa_pdf = report_service.generate_report(scan_data, site_url)
            qa_path = os.path.join(REPORTS_DIR, f"qa_report_{scan.id}.pdf")
            with open(qa_path, 'wb') as f:
                f.write(qa_pdf)
            scan.pdf_path = qa_path

            errors_pdf = report_service.generate_errors_report(scan_data, site_url)
            errors_path = os.path.join(REPORTS_DIR, f"errors_report_{scan.id}.pdf")
            with open(errors_path, 'wb') as f:
                f.write(errors_pdf)
            scan.errors_pdf_path = errors_path
            db.commit()
            logger.info(f"Saved PDFs for scan {scan.id}")
        except Exception as pdf_err:
            logger.error(f"Failed to auto-save PDFs for scan {scan.id}: {pdf_err}", exc_info=True)

        clear_scan_progress(site_id)
        logger.info(f"Scan completed for site {site_id}: score={scan.overall_score}, pages={scan.pages_scanned}")
        
    except Exception as e:
        logger.error(f"Error during scan {site_id}: {e}", exc_info=True)
        try:
            if db:
                try:
                    db.rollback()
                except:
                    pass
                try:
                    db.close()
                except:
                    pass
            fresh_db = get_db_with_retry()
            if fresh_db:
                site = fresh_db.query(Site).filter(Site.id == site_id).first()
                if site:
                    site.status = SiteStatus.FAILED
                    err_text = f"Scan failed: {str(e)[:240]}"
                    existing_scan = None
                    try:
                        existing_scan = fresh_db.query(Scan).filter(Scan.id == scan_id).first() if scan_id else None
                    except Exception:
                        existing_scan = None
                    if existing_scan:
                        existing_scan.error_message = err_text
                        existing_scan.overall_score = -1
                        existing_scan.grade = "F"
                    else:
                        fresh_db.add(Scan(
                            site_id=site_id,
                            overall_score=-1,
                            grade="F",
                            pages_scanned=0,
                            issues_found=0,
                            error_message=err_text,
                        ))
                    fresh_db.commit()
                    logger.info(f"Marked scan {site_id} as failed due to: {e}")
                fresh_db.close()
            clear_scan_progress(site_id)
        except Exception as inner_e:
            logger.error(f"Failed to mark scan as failed: {inner_e}")
        return
    finally:
        if db:
            try:
                db.close()
            except:
                pass
