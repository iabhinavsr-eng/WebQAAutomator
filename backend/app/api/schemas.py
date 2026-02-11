from pydantic import BaseModel, EmailStr, HttpUrl
from typing import Optional, List
from datetime import datetime
from ..models.user import UserRole
from ..models.site import SiteStatus, CheckCategory, CheckStatus, Severity

class UserBase(BaseModel):
    email: EmailStr
    role: UserRole = UserRole.QA

class UserCreate(UserBase):
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(UserBase):
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse

class SiteCreate(BaseModel):
    url: str

class SiteResponse(BaseModel):
    id: int
    url: str
    owner_id: int
    last_scanned: Optional[datetime]
    qa_score: float
    status: SiteStatus
    created_at: datetime
    
    class Config:
        from_attributes = True

class ScanRequest(BaseModel):
    url: str
    max_pages: Optional[int] = 400

class AuditResultResponse(BaseModel):
    id: int
    category: CheckCategory
    check_name: str
    status: CheckStatus
    severity: Severity
    page_url: Optional[str]
    details: Optional[str]
    image_src: Optional[str] = None
    timestamp: datetime
    
    class Config:
        from_attributes = True

class ScanResponse(BaseModel):
    id: int
    site_id: int
    scan_date: datetime
    overall_score: float
    grade: str
    development_score: float
    design_score: float
    content_score: float
    seo_score: float
    accessibility_score: float
    performance_score: float
    pages_scanned: int
    issues_found: int
    audit_results: List[AuditResultResponse] = []
    
    class Config:
        from_attributes = True

class ScanStatus(BaseModel):
    status: str
    message: str
    scan_id: Optional[int] = None

class ChatRequest(BaseModel):
    scan_id: int
    message: str
    conversation_history: List[dict] = []
