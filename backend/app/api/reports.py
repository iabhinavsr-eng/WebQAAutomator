from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy.orm import Session
from ..core.database import get_db
from ..models.user import User
from ..models.site import Scan
from .deps import get_current_user
from ..services.report_service import ReportService

router = APIRouter(prefix="/reports", tags=["Reports"])

@router.get("/{scan_id}")
def download_report(
    scan_id: int,
    db: Session = Depends(get_db)
):
    """Download PDF report for a scan (public access)"""
    scan = db.query(Scan).filter(Scan.id == scan_id).first()
    if not scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scan not found"
        )
    
    scan_data = {
        'scan_date': scan.scan_date.strftime('%Y-%m-%d %H:%M:%S'),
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
                'severity': r.severity.value
            }
            for r in scan.audit_results
        ]
    }
    
    report_service = ReportService()
    pdf_bytes = report_service.generate_report(scan_data, scan.site.url)
    
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename=qa_report_{scan_id}.pdf"
        }
    )

@router.get("/errors/{scan_id}")
def download_errors_report(
    scan_id: int,
    db: Session = Depends(get_db)
):
    """Download comprehensive PDF report of all errors for a scan (public access)"""
    try:
        scan = db.query(Scan).filter(Scan.id == scan_id).first()
        if not scan:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Scan not found"
            )
        
        if not scan.audit_results or len(scan.audit_results) == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Scan has no audit results yet. Please wait for the scan to complete."
            )
        
        scan_data = {
            'scan_date': scan.scan_date.strftime('%Y-%m-%d %H:%M:%S') if scan.scan_date is not None else 'N/A',
            'overall_score': scan.overall_score,
            'grade': scan.grade,
            'pages_scanned': scan.pages_scanned,
            'issues_found': scan.issues_found,
            'audit_results': [
                {
                    'category': r.category.value,
                    'check_name': r.check_name,
                    'status': r.status.value,
                    'severity': r.severity.value,
                    'details': r.details
                }
                for r in scan.audit_results
            ]
        }
        
        report_service = ReportService()
        pdf_bytes = report_service.generate_errors_report(scan_data, scan.site.url)
        
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f"attachment; filename=errors_report_{scan_id}.pdf"
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate error report: {str(e)}"
        )
