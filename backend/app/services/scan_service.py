import asyncio
from datetime import datetime
from sqlalchemy.orm import Session
from ..core.database import SessionLocal
from ..models.site import Site, Scan, AuditResult, SiteStatus
from .crawler_service import CrawlerService
from .accessibility_service import AccessibilityService
from .performance_service import PerformanceService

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

def run_full_scan(site_id: int, max_pages: int = 400):
    """Run complete scan for a site (runs in background)"""
    db = SessionLocal()
    
    try:
        site = db.query(Site).filter(Site.id == site_id).first()
        if not site:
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
                details=result.get('details')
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
        
    except Exception as e:
        print(f"Error during scan: {e}")
        site.status = SiteStatus.FAILED
        db.commit()
    finally:
        db.close()
