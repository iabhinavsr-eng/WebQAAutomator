import asyncio
import time
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy.exc import OperationalError
from sqlalchemy import text
from ..core.database import SessionLocal
from ..models.site import Site, Scan, AuditResult, SiteStatus
from .crawler_service import CrawlerService
from .accessibility_service import AccessibilityService
from .performance_service import PerformanceService
import logging

logger = logging.getLogger(__name__)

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

def run_full_scan(site_id: int, max_pages: int = 400):
    """Run complete scan for a site (runs in background)"""
    site = None
    db = None
    
    try:
        db = get_db_with_retry()
        if not db:
            logger.error(f"Could not connect to database for scan {site_id}")
            return
        
        site = db.query(Site).filter(Site.id == site_id).first()
        if not site:
            logger.error(f"Site {site_id} not found")
            return
        
        scan = Scan(site_id=site_id)
        db.add(scan)
        db.commit()
        db.refresh(scan)
        
        crawler = CrawlerService(site.url, max_pages)
        asyncio.run(crawler.crawl())
        
        crawler_results = crawler.get_results()
        
        for result in crawler_results:
            audit_result = AuditResult(
                scan_id=scan.id,
                category=result['category'],
                check_name=result['check_name'],
                status=result['status'],
                severity=result['severity'],
                page_url=result.get('page_url'),
                details=result.get('details'),
                image_src=result.get('image_src')
            )
            db.add(audit_result)
        
        scan.pages_scanned = crawler.pages_crawled
        scan.development_score = crawler.get_category_score('development')
        scan.design_score = crawler.get_category_score('design')
        scan.content_score = crawler.get_category_score('content')
        scan.seo_score = crawler.get_category_score('seo')
        
        accessibility_service = AccessibilityService()
        accessibility_score = accessibility_service.check_url(site.url)
        scan.accessibility_score = accessibility_score
        
        performance_service = PerformanceService()
        performance_score = performance_service.check_url(site.url)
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
        logger.info(f"Scan completed for site {site_id}: score={scan.overall_score}, pages={scan.pages_scanned}")
        
    except Exception as e:
        logger.error(f"Error during scan {site_id}: {e}", exc_info=True)
        try:
            if db is None:
                db = get_db_with_retry()
            if db:
                site = db.query(Site).filter(Site.id == site_id).first()
                if site:
                    site.status = SiteStatus.FAILED
                    error_scan = Scan(
                        site_id=site_id,
                        overall_score=-1,
                        grade="F",
                        pages_scanned=0,
                        issues_found=0
                    )
                    db.add(error_scan)
                    db.commit()
                    logger.info(f"Marked scan {site_id} as failed due to: {e}")
        except Exception as inner_e:
            logger.error(f"Failed to mark scan as failed: {inner_e}")
    finally:
        if db:
            db.close()
