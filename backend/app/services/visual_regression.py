from PIL import Image, ImageChops
import io
from typing import Tuple, Optional

class VisualRegressionService:
    """Service for comparing images and detecting visual differences"""
    
    def compare_images(self, baseline_path: str, current_path: str) -> Tuple[float, Optional[bytes]]:
        """
        Compare two images and return difference percentage and diff image
        
        Args:
            baseline_path: Path to baseline image
            current_path: Path to current image
            
        Returns:
            Tuple of (difference_percentage, diff_image_bytes)
        """
        try:
            baseline = Image.open(baseline_path)
            current = Image.open(current_path)
            
            if baseline.size != current.size:
                current = current.resize(baseline.size)
            
            diff = ImageChops.difference(baseline, current)
            
            diff_pixels = sum(sum(1 for p in row if p != (0, 0, 0)) 
                            for row in diff.getdata())
            total_pixels = baseline.size[0] * baseline.size[1]
            
            difference_percentage = (diff_pixels / total_pixels) * 100
            
            diff_bytes_io = io.BytesIO()
            diff.save(diff_bytes_io, format='PNG')
            diff_bytes = diff_bytes_io.getvalue()
            
            return difference_percentage, diff_bytes
            
        except Exception as e:
            print(f"Image comparison error: {e}")
            return 0.0, None
    
    def compare_from_bytes(self, baseline_bytes: bytes, current_bytes: bytes) -> Tuple[float, Optional[bytes]]:
        """Compare images from bytes data"""
        try:
            baseline = Image.open(io.BytesIO(baseline_bytes))
            current = Image.open(io.BytesIO(current_bytes))
            
            if baseline.size != current.size:
                current = current.resize(baseline.size)
            
            diff = ImageChops.difference(baseline, current)
            
            diff_data = list(diff.getdata())
            diff_pixels = sum(1 for pixel in diff_data if pixel != (0, 0, 0))
            total_pixels = baseline.size[0] * baseline.size[1]
            
            difference_percentage = (diff_pixels / total_pixels) * 100
            
            diff_bytes_io = io.BytesIO()
            diff.save(diff_bytes_io, format='PNG')
            diff_bytes = diff_bytes_io.getvalue()
            
            return difference_percentage, diff_bytes
            
        except Exception as e:
            print(f"Image comparison error: {e}")
            return 0.0, None
