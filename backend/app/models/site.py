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

class Severity(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class Site(Base):
    __tablename__ = "sites"

    id = Column(Integer, primary_key=True, index=True)
    url = Column(String, nullable=False, index=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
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
    details = Column(Text, nullable=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    
    scan = relationship("Scan", back_populates="audit_results")
    
    def __repr__(self):
        return f"<AuditResult {self.check_name} - {self.status}>"
