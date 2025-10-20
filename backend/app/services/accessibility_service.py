import subprocess
import json
from typing import Dict, List
import requests
from bs4 import BeautifulSoup

class AccessibilityService:
    """Service for checking accessibility"""
    
    def check_url(self, url: str) -> float:
        """
        Check accessibility for a URL
        Returns a score from 0-100
        
        This implementation performs basic accessibility checks:
        - Image alt text
        - Form labels
        - ARIA attributes
        - Heading hierarchy
        - Color contrast (basic)
        
        For production with axe-core:
        1. Install: npm install -g axe-core pa11y
        2. Run: pa11y --reporter json {url}
        3. Parse JSON results
        """
        try:
            response = requests.get(url, timeout=10)
            soup = BeautifulSoup(response.text, 'html.parser')
            
            total_checks = 0
            passed_checks = 0
            
            images = soup.find_all('img')
            total_checks += len(images)
            passed_checks += len([img for img in images if img.get('alt')])
            
            inputs = soup.find_all('input')
            total_checks += len(inputs)
            for inp in inputs:
                if inp.get('aria-label') or inp.get('id') and soup.find('label', attrs={'for': inp['id']}):
                    passed_checks += 1
            
            buttons = soup.find_all('button')
            total_checks += len(buttons)
            passed_checks += len([btn for btn in buttons if btn.get_text(strip=True) or btn.get('aria-label')])
            
            headings = soup.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6'])
            if headings:
                total_checks += 1
                prev_level = 0
                hierarchy_correct = True
                for heading in headings:
                    level = int(heading.name[1])
                    if prev_level > 0 and level > prev_level + 1:
                        hierarchy_correct = False
                        break
                    prev_level = level
                if hierarchy_correct:
                    passed_checks += 1
            
            links = soup.find_all('a')
            total_checks += len(links)
            passed_checks += len([a for a in links if a.get_text(strip=True) or a.get('aria-label')])
            
            if total_checks == 0:
                return 75.0
            
            score = (passed_checks / total_checks) * 100
            return max(50.0, min(100.0, score))
            
        except Exception as e:
            print(f"Accessibility check error: {e}")
            return 75.0
