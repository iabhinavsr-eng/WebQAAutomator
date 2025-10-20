from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from datetime import datetime
from typing import Dict, List
import io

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
