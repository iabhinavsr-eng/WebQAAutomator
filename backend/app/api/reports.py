import io
import os
import json
import zipfile
from urllib.parse import urlparse
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response, FileResponse
from sqlalchemy.orm import Session
from ..core.database import get_db
from ..models.site import Scan, VisualAsset
from ..services.report_service import ReportService

router = APIRouter(prefix="/reports", tags=["Reports"])


def _scan_data_dict(scan, include_details: bool = False) -> dict:
    base = {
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
    }
    audit_results = []
    for r in scan.audit_results:
        item = {
            'category': r.category.value if r.category else None,
            'check_name': r.check_name,
            'status': r.status.value if r.status else None,
            'severity': r.severity.value if r.severity else None,
        }
        if include_details:
            item['details'] = r.details
            item['page_url'] = r.page_url
        audit_results.append(item)
    base['audit_results'] = audit_results
    return base


def _safe_filename_from_url(url: str) -> str:
    host = urlparse(url).hostname or "site"
    return host.replace('.', '_').replace(':', '_')


@router.get("/{site_id}")
def download_report(site_id: int, db: Session = Depends(get_db)):
    """Download summary PDF report for the latest scan of a site."""
    scan = db.query(Scan).filter(Scan.site_id == site_id).order_by(Scan.scan_date.desc()).first()
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")

    if scan.pdf_path and os.path.exists(scan.pdf_path):
        return FileResponse(
            scan.pdf_path,
            media_type="application/pdf",
            filename=f"qa_report_{site_id}.pdf",
        )

    scan_data = _scan_data_dict(scan)
    pdf_bytes = ReportService().generate_report(scan_data, scan.site.url)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=qa_report_{site_id}.pdf"},
    )


@router.get("/errors/{site_id}")
def download_errors_report(site_id: int, db: Session = Depends(get_db)):
    """Download comprehensive errors PDF report for the latest scan of a site."""
    try:
        scan = db.query(Scan).filter(Scan.site_id == site_id).order_by(Scan.scan_date.desc()).first()
        if not scan:
            raise HTTPException(status_code=404, detail="Scan not found")

        if scan.errors_pdf_path and os.path.exists(scan.errors_pdf_path):
            return FileResponse(
                scan.errors_pdf_path,
                media_type="application/pdf",
                filename=f"errors_report_{site_id}.pdf",
            )

        if not scan.audit_results or len(scan.audit_results) == 0:
            raise HTTPException(
                status_code=404,
                detail="Scan has no audit results yet. Please wait for the scan to complete.",
            )

        scan_data = _scan_data_dict(scan, include_details=True)
        pdf_bytes = ReportService().generate_errors_report(scan_data, scan.site.url)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=errors_report_{site_id}.pdf"},
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate error report: {str(e)}")


@router.get("/backup/{site_id}")
def download_backup(site_id: int, db: Session = Depends(get_db)):
    """Download a complete backup zip containing PDFs, JSON results, and screenshots."""
    scan = db.query(Scan).filter(Scan.site_id == site_id).order_by(Scan.scan_date.desc()).first()
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")

    site_url = scan.site.url if scan.site else ""
    safe_host = _safe_filename_from_url(site_url)

    buffer = io.BytesIO()
    try:
        with zipfile.ZipFile(buffer, mode='w', compression=zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
            scan_data_full = _scan_data_dict(scan, include_details=True)
            scan_data_full['site_url'] = site_url
            scan_data_full['scan_id'] = scan.id
            scan_data_full['error_message'] = scan.error_message
            zf.writestr(
                "scan_results.json",
                json.dumps(scan_data_full, indent=2, default=str).encode('utf-8'),
            )

            report_service = ReportService()

            qa_pdf_bytes = None
            if scan.pdf_path and os.path.exists(scan.pdf_path):
                with open(scan.pdf_path, 'rb') as f:
                    qa_pdf_bytes = f.read()
            else:
                try:
                    qa_pdf_bytes = report_service.generate_report(_scan_data_dict(scan), site_url)
                except Exception:
                    qa_pdf_bytes = None
            if qa_pdf_bytes:
                zf.writestr("qa_report.pdf", qa_pdf_bytes)

            errors_pdf_bytes = None
            if scan.errors_pdf_path and os.path.exists(scan.errors_pdf_path):
                with open(scan.errors_pdf_path, 'rb') as f:
                    errors_pdf_bytes = f.read()
            elif scan.audit_results:
                try:
                    errors_pdf_bytes = report_service.generate_errors_report(scan_data_full, site_url)
                except Exception:
                    errors_pdf_bytes = None
            if errors_pdf_bytes:
                zf.writestr("errors_report.pdf", errors_pdf_bytes)

            visual_assets = db.query(VisualAsset).filter(VisualAsset.scan_id == scan.id).all()
            for asset in visual_assets:
                if not asset.file_path:
                    continue
                disk_path = asset.file_path
                if disk_path.startswith('/'):
                    candidate = os.path.join(os.getcwd(), 'backend', disk_path.lstrip('/'))
                    if not os.path.exists(candidate):
                        candidate = disk_path
                    disk_path = candidate
                if not os.path.exists(disk_path):
                    continue
                base_name = os.path.basename(disk_path)
                safe_name = ''.join(c if c.isalnum() or c in '._-' else '_' for c in base_name)
                arcname = f"screenshots/{asset.viewport or 'default'}/{safe_name}"
                try:
                    zf.write(disk_path, arcname=arcname)
                except Exception:
                    continue

            readme = (
                f"WebQA Automator — Scan Backup\n"
                f"Site: {site_url}\n"
                f"Scan ID: {scan.id}\n"
                f"Scan Date: {scan.scan_date}\n"
                f"Overall Score: {scan.overall_score}\n"
                f"Grade: {scan.grade}\n\n"
                f"Contents:\n"
                f"  - scan_results.json: full structured results\n"
                f"  - qa_report.pdf: summary report\n"
                f"  - errors_report.pdf: detailed errors report\n"
                f"  - screenshots/: captured screenshots by viewport\n"
            )
            zf.writestr("README.txt", readme.encode('utf-8'))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to build backup zip: {str(e)}")

    buffer.seek(0)
    data = buffer.getvalue()
    filename = f"webqa_backup_{safe_host}_{scan.id}.zip"
    return Response(
        content=data,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(data)),
        },
    )
