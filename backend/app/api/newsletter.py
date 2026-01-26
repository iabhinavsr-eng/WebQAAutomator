from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict
import logging

from ..services.newsletter_service import NewsletterService

logger = logging.getLogger(__name__)

router = APIRouter()

class ImageData(BaseModel):
    url: Optional[str] = None
    base64: Optional[str] = None
    format: Optional[str] = "jpeg"

class NewsletterAnalysisRequest(BaseModel):
    html_content: str
    images: Optional[List[ImageData]] = None

class NewsletterAnalysisResponse(BaseModel):
    overall_score: int
    grade: str
    content_quality: Dict
    image_analysis: List[Dict]
    layout: Dict
    cta_analysis: Dict
    accessibility: Dict
    summary: str
    recommendations: List[str]

@router.post("/analyze", response_model=NewsletterAnalysisResponse)
async def analyze_newsletter(request: NewsletterAnalysisRequest):
    """
    Analyze a newsletter for quality, content-image matching, and best practices
    """
    try:
        service = NewsletterService()
        
        images = None
        if request.images:
            images = []
            for img in request.images:
                if img.base64:
                    images.append({
                        'type': 'base64',
                        'data': img.base64,
                        'format': img.format or 'jpeg'
                    })
                elif img.url:
                    images.append({
                        'type': 'url',
                        'url': img.url
                    })
        
        result = await service.analyze_newsletter(
            html_content=request.html_content,
            images=images
        )
        
        return result
        
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        raise HTTPException(status_code=500, detail="AI service not configured properly")
    except Exception as e:
        logger.error(f"Newsletter analysis error: {e}")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)[:100]}")
