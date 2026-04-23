from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Float, Text, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime
import enum
from ..core.database import Base

class SiteStatus(str, enum.Enum):
    PENDING_SCAN = "pending_scan"
    SCANNING = "scanning"
    PENDING_FIX = "pending_fix"
    PASSED_QA = "passed_qa"
    FAILED = "failed"

class CheckCategory(str, enum.Enum):
    DEVELOPMENT = "development"
    DESIGN = "design"
    CONTENT = "content"
    SEO = "seo"
    ACCESSIBILITY = "accessibility"
    PERFORMANCE = "performance"

class CheckStatus(str, enum.Enum):
    PASS = "pass"
    FAIL = "fail"
    WARNING = "warning"
    INFO = "info"

class Severity(str, enum.Enum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class NavType(str, enum.Enum):
    MAIN_NAV = "main_nav"
    SERVICE_SUBPAGE = "service_subpage"
    SERVICE_AREA = "service_area"
    OTHER = "other"

class Site(Base):
    __tablename__ = "sites"

    id = Column(Integer, primary_key=True, index=True)
    url = Column(String, nullable=False, index=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    last_scanned = Column(DateTime(timezone=True), nullable=True)
    qa_score = Column(Float, default=0.0)
    status = Column(Enum(SiteStatus), default=SiteStatus.PENDING_SCAN)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    scans = relationship("Scan", back_populates="site", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Site {self.url}>"

class Scan(Base):
    __tablename__ = "scans"

    id = Column(Integer, primary_key=True, index=True)
    site_id = Column(Integer, ForeignKey("sites.id"), nullable=False)
    scan_date = Column(DateTime(timezone=True), server_default=func.now())
    overall_score = Column(Float, default=0.0)
    grade = Column(String(1), default="F")
    
    development_score = Column(Float, default=0.0)
    design_score = Column(Float, default=0.0)
    content_score = Column(Float, default=0.0)
    seo_score = Column(Float, default=0.0)
    accessibility_score = Column(Float, default=0.0)
    performance_score = Column(Float, default=0.0)
    
    pages_scanned = Column(Integer, default=0)
    issues_found = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    pdf_path = Column(String(500), nullable=True)
    errors_pdf_path = Column(String(500), nullable=True)
    
    site = relationship("Site", back_populates="scans")
    audit_results = relationship("AuditResult", back_populates="scan", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Scan {self.id} for Site {self.site_id}>"

class AuditResult(Base):
    __tablename__ = "audit_results"

    id = Column(Integer, primary_key=True, index=True)
    scan_id = Column(Integer, ForeignKey("scans.id"), nullable=False)
    category = Column(Enum(CheckCategory), nullable=False)
    check_name = Column(String, nullable=False)
    status = Column(Enum(CheckStatus), nullable=False)
    severity = Column(Enum(Severity), default=Severity.MEDIUM)
    page_url = Column(String, nullable=True)
    nav_type = Column(Enum(NavType), nullable=True)
    details = Column(Text, nullable=True)
    viewport = Column(String, nullable=True)
    media_type = Column(String, nullable=True)
    ai_confidence = Column(Float, nullable=True)
    image_src = Column(String, nullable=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    
    scan = relationship("Scan", back_populates="audit_results")
    
    def __repr__(self):
        return f"<AuditResult {self.check_name} - {self.status}>"

class VisualAsset(Base):
    __tablename__ = "visual_assets"
    
    id = Column(Integer, primary_key=True, index=True)
    scan_id = Column(Integer, ForeignKey("scans.id"), nullable=False)
    page_url = Column(String, nullable=False)
    asset_type = Column(String, nullable=False)
    viewport = Column(String, nullable=False)
    selector = Column(String, nullable=True)
    checksum = Column(String, nullable=True)
    file_path = Column(String, nullable=True)
    analysis_result = Column(Text, nullable=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    
    scan = relationship("Scan")
    
    def __repr__(self):
        return f"<VisualAsset {self.asset_type} on {self.page_url}>"

class FormTest(Base):
    __tablename__ = "form_tests"
    
    id = Column(Integer, primary_key=True, index=True)
    scan_id = Column(Integer, ForeignKey("scans.id"), nullable=False)
    page_url = Column(String, nullable=False)
    form_selector = Column(String, nullable=True)
    test_type = Column(String, nullable=False)
    status = Column(Enum(CheckStatus), nullable=False)
    evidence_url = Column(String, nullable=True)
    details = Column(Text, nullable=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    
    scan = relationship("Scan")
    
    def __repr__(self):
        return f"<FormTest {self.test_type} on {self.page_url}>"

class TrackingEvent(Base):
    __tablename__ = "tracking_events"
    
    id = Column(Integer, primary_key=True, index=True)
    scan_id = Column(Integer, ForeignKey("scans.id"), nullable=False)
    page_url = Column(String, nullable=False)
    event_type = Column(String, nullable=False)
    detected = Column(Integer, default=0)
    details = Column(Text, nullable=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    
    scan = relationship("Scan")
    
    def __repr__(self):
        return f"<TrackingEvent {self.event_type} on {self.page_url}>"
