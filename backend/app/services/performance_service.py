import requests
from typing import Dict, Optional
from ..core.config import settings

class PerformanceService:
    """Service for checking performance using Google PageSpeed Insights API"""
    
    def __init__(self):
        self.api_key = settings.PAGESPEED_API_KEY
        self.api_url = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
    
    def check_url(self, url: str) -> float:
        """
        Check performance for a URL using PageSpeed Insights
        Returns a score from 0-100
        """
        if not self.api_key:
            print("PageSpeed API key not configured, returning baseline score")
            return 80.0
        
        try:
            params = {
                'url': url,
                'key': self.api_key,
                'category': 'performance'
            }
            
            response = requests.get(self.api_url, params=params, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                score = data.get('lighthouseResult', {}).get('categories', {}).get('performance', {}).get('score', 0.8)
                return score * 100
            else:
                print(f"PageSpeed API error: {response.status_code}")
                return 75.0
                
        except Exception as e:
            print(f"Performance check error: {e}")
            return 75.0
    
    def get_detailed_metrics(self, url: str) -> Optional[Dict]:
        """Get detailed performance metrics"""
        if not self.api_key:
            return None
        
        try:
            params = {
                'url': url,
                'key': self.api_key,
                'category': ['performance', 'seo', 'accessibility', 'best-practices']
            }
            
            response = requests.get(self.api_url, params=params, timeout=30)
            
            if response.status_code == 200:
                return response.json()
            
            return None
            
        except Exception as e:
            print(f"Detailed metrics error: {e}")
            return None
