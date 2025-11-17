from reportlab.lib.pagesizes import letter, A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from datetime import datetime
from typing import Dict, List
import io
import json

class ReportService:
    """Service for generating PDF reports"""
    
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.title_style = ParagraphStyle(
            'CustomTitle',
            parent=self.styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#1e40af'),
            spaceAfter=30,
            alignment=TA_CENTER
        )
        self.heading_style = ParagraphStyle(
            'CustomHeading',
            parent=self.styles['Heading2'],
            fontSize=16,
            textColor=colors.HexColor('#1e40af'),
            spaceAfter=12
        )
    
    def generate_report(self, scan_data: Dict, site_url: str) -> bytes:
        """
        Generate PDF report for a scan
        
        Args:
            scan_data: Dictionary containing scan results
            site_url: URL of the scanned site
            
        Returns:
            PDF file as bytes
        """
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter)
        story = []
        
        story.append(Paragraph("WebQA Automator Report", self.title_style))
        story.append(Spacer(1, 0.2*inch))
        
        info_data = [
            ['Site URL:', site_url],
            ['Scan Date:', scan_data.get('scan_date', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))],
            ['Overall Score:', f"{scan_data.get('overall_score', 0):.1f}"],
            ['Grade:', scan_data.get('grade', 'F')],
            ['Pages Scanned:', str(scan_data.get('pages_scanned', 0))],
            ['Issues Found:', str(scan_data.get('issues_found', 0))]
        ]
        
        info_table = Table(info_data, colWidths=[2*inch, 4*inch])
        info_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e5e7eb')),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey)
        ]))
        story.append(info_table)
        story.append(Spacer(1, 0.3*inch))
        
        story.append(Paragraph("Category Scores", self.heading_style))
        
        categories = [
            ['Category', 'Score'],
            ['Development', f"{scan_data.get('development_score', 0):.1f}"],
            ['Design', f"{scan_data.get('design_score', 0):.1f}"],
            ['Content', f"{scan_data.get('content_score', 0):.1f}"],
            ['SEO', f"{scan_data.get('seo_score', 0):.1f}"],
            ['Accessibility', f"{scan_data.get('accessibility_score', 0):.1f}"],
            ['Performance', f"{scan_data.get('performance_score', 0):.1f}"]
        ]
        
        category_table = Table(categories, colWidths=[3*inch, 2*inch])
        category_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e40af')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        story.append(category_table)
        story.append(Spacer(1, 0.3*inch))
        
        if 'audit_results' in scan_data and scan_data['audit_results']:
            story.append(Paragraph("Issues Detected", self.heading_style))
            
            issues_data = [['Category', 'Check', 'Status', 'Severity']]
            
            for result in scan_data['audit_results'][:50]:
                issues_data.append([
                    result.get('category', 'N/A'),
                    result.get('check_name', 'N/A'),
                    result.get('status', 'N/A'),
                    result.get('severity', 'N/A')
                ])
            
            issues_table = Table(issues_data, colWidths=[1.5*inch, 2*inch, 1*inch, 1*inch])
            issues_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e40af')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))
            story.append(issues_table)
        
        story.append(Spacer(1, 0.5*inch))
        story.append(Paragraph("Generated by WebQA Automator", self.styles['Normal']))
        
        doc.build(story)
        
        pdf_bytes = buffer.getvalue()
        buffer.close()
        
        return pdf_bytes
    
    def generate_errors_report(self, scan_data: Dict, site_url: str) -> bytes:
        """
        Generate comprehensive PDF report of all errors found during scan
        
        Args:
            scan_data: Dictionary containing scan results with audit_results
            site_url: URL of the scanned site
            
        Returns:
            PDF file as bytes with all errors grouped by category
        """
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter, topMargin=0.5*inch, bottomMargin=0.5*inch)
        story = []
        
        # Title
        story.append(Paragraph("WebQA Automator - All Errors Report", self.title_style))
        story.append(Spacer(1, 0.2*inch))
        
        # Scan info
        info_data = [
            ['Site URL:', site_url],
            ['Scan Date:', scan_data.get('scan_date', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))],
            ['Total Errors:', str(scan_data.get('issues_found', 0))],
            ['Pages Scanned:', str(scan_data.get('pages_scanned', 0))],
            ['Overall Grade:', scan_data.get('grade', 'F')]
        ]
        
        info_table = Table(info_data, colWidths=[1.5*inch, 5*inch])
        info_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e5e7eb')),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey)
        ]))
        story.append(info_table)
        story.append(Spacer(1, 0.3*inch))
        
        # Group errors by category
        if 'audit_results' in scan_data and scan_data['audit_results']:
            errors_by_category = {}
            for result in scan_data['audit_results']:
                if result.get('status') in ['fail', 'warning']:
                    category = result.get('category', 'Other')
                    if category not in errors_by_category:
                        errors_by_category[category] = []
                    errors_by_category[category].append(result)
            
            if errors_by_category:
                # Error style for details
                error_detail_style = ParagraphStyle(
                    'ErrorDetail',
                    parent=self.styles['Normal'],
                    fontSize=8,
                    leftIndent=10,
                    spaceAfter=6
                )
                
                # Category heading style
                category_heading_style = ParagraphStyle(
                    'CategoryHeading',
                    parent=self.styles['Heading3'],
                    fontSize=12,
                    textColor=colors.HexColor('#dc2626'),
                    spaceAfter=8,
                    spaceBefore=12
                )
                
                # Process each category
                for idx, (category, errors) in enumerate(sorted(errors_by_category.items())):
                    # Add page break between categories (except first one)
                    if idx > 0:
                        story.append(PageBreak())
                    
                    # Category heading
                    story.append(Paragraph(f"{category} ({len(errors)} errors)", category_heading_style))
                    story.append(Spacer(1, 0.1*inch))
                    
                    # Process each error in this category
                    for error_idx, error in enumerate(errors, 1):
                        # Error header
                        severity_color = colors.HexColor('#dc2626') if error.get('severity') == 'high' else colors.HexColor('#ea580c')
                        
                        error_header_data = [[
                            f"{error_idx}. {error.get('check_name', 'Unknown Check')}",
                            f"Severity: {error.get('severity', 'N/A').upper()}"
                        ]]
                        
                        error_header = Table(error_header_data, colWidths=[4.5*inch, 2*inch])
                        error_header.setStyle(TableStyle([
                            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fee2e2')),
                            ('TEXTCOLOR', (0, 0), (0, 0), colors.black),
                            ('TEXTCOLOR', (1, 0), (1, 0), severity_color),
                            ('ALIGN', (0, 0), (0, 0), 'LEFT'),
                            ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
                            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
                            ('FONTSIZE', (0, 0), (-1, -1), 9),
                            ('TOPPADDING', (0, 0), (-1, -1), 6),
                            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                            ('LEFTPADDING', (0, 0), (-1, -1), 8),
                            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
                        ]))
                        story.append(error_header)
                        
                        # Error details
                        details = error.get('details', {})
                        if details is None:
                            details = {}
                        elif isinstance(details, str):
                            try:
                                details = json.loads(details)
                            except:
                                details = {'message': details}
                        elif not isinstance(details, dict):
                            details = {}
                        
                        # Description
                        description = details.get('description', details.get('message', 'No description available'))
                        story.append(Paragraph(f"<b>Description:</b> {description}", error_detail_style))
                        
                        # Page URL where error was found (clickable)
                        page_url = error.get('page_url')
                        if page_url:
                            clickable_page = f'<link href="{page_url}" color="blue"><u>{page_url}</u></link>'
                            story.append(Paragraph(f"<b>Found on page:</b> {clickable_page}", error_detail_style))
                        
                        # URLs affected (with clickable links)
                        urls = details.get('urls', [])
                        if urls:
                            if len(urls) > 10:
                                url_links = "<br/>".join(f'  • <link href="{url}" color="blue"><u>{url}</u></link>' for url in urls[:10])
                                url_text = f"<b>Affected URLs ({len(urls)} total):</b><br/>" + url_links + f"<br/>  ... and {len(urls) - 10} more"
                            else:
                                url_links = "<br/>".join(f'  • <link href="{url}" color="blue"><u>{url}</u></link>' for url in urls)
                                url_text = f"<b>Affected URLs:</b><br/>" + url_links
                            story.append(Paragraph(url_text, error_detail_style))
                        elif 'url' in details:
                            clickable_url = f'<link href="{details["url"]}" color="blue"><u>{details["url"]}</u></link>'
                            story.append(Paragraph(f"<b>URL:</b> {clickable_url}", error_detail_style))
                        
                        # Image URLs (for image-related errors) with clickable links
                        if 'image_urls' in details:
                            image_urls = details['image_urls']
                            if len(image_urls) > 10:
                                img_links = "<br/>".join(f'  • <link href="{url}" color="blue"><u>{url}</u></link>' for url in image_urls[:10])
                                img_text = f"<b>Images ({len(image_urls)} total):</b><br/>" + img_links + f"<br/>  ... and {len(image_urls) - 10} more"
                            else:
                                img_links = "<br/>".join(f'  • <link href="{url}" color="blue"><u>{url}</u></link>' for url in image_urls)
                                img_text = f"<b>Images:</b><br/>" + img_links
                            story.append(Paragraph(img_text, error_detail_style))
                        
                        # Count information
                        if 'count' in details:
                            story.append(Paragraph(f"<b>Count:</b> {details['count']}", error_detail_style))
                        
                        # Additional context
                        for key in ['examples', 'recommendation', 'fix', 'impact']:
                            if key in details:
                                value = details[key]
                                if isinstance(value, list):
                                    value = ", ".join(str(v) for v in value[:5])
                                story.append(Paragraph(f"<b>{key.title()}:</b> {value}", error_detail_style))
                        
                        story.append(Spacer(1, 0.15*inch))
            else:
                story.append(Paragraph("No errors found! Your website passed all checks.", self.styles['Normal']))
        else:
            story.append(Paragraph("No scan results available.", self.styles['Normal']))
        
        # Footer
        story.append(Spacer(1, 0.3*inch))
        story.append(Paragraph(
            f"Generated by WebQA Automator on {datetime.now().strftime('%Y-%m-%d at %H:%M:%S')}",
            self.styles['Normal']
        ))
        
        doc.build(story)
        
        pdf_bytes = buffer.getvalue()
        buffer.close()
        
        return pdf_bytes
