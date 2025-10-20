from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import Response
from sqlalchemy.orm import Session
from ..core.database import get_db
from ..models.user import User
from .deps import get_current_user
from ..services.visual_regression import VisualRegressionService
import io

router = APIRouter(prefix="/visual-diff", tags=["Visual Regression"])

@router.post("/compare")
async def compare_screenshots(
    baseline: UploadFile = File(...),
    current: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Compare two screenshots and return difference percentage and diff image"""
    try:
        baseline_bytes = await baseline.read()
        current_bytes = await current.read()
        
        visual_service = VisualRegressionService()
        diff_percentage, diff_image = visual_service.compare_from_bytes(baseline_bytes, current_bytes)
        
        if diff_image:
            return Response(
                content=diff_image,
                media_type="image/png",
                headers={
                    "X-Diff-Percentage": str(diff_percentage),
                    "Content-Disposition": "inline; filename=diff.png"
                }
            )
        else:
            raise HTTPException(status_code=500, detail="Failed to generate diff image")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Image comparison failed: {str(e)}")
