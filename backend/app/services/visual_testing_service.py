import asyncio
import logging
from typing import Dict, List, Optional, Tuple
from pathlib import Path
import json
from collections import Counter

from app.services.playwright_service import PlaywrightService, ViewportConfig
from app.services.ai_utils import AIUtilsService
from app.services.visual_regression import VisualRegressionService

logger = logging.getLogger(__name__)

class VisualTestingService:
    def __init__(self):
        self.ai_utils = AIUtilsService()
        self.visual_regression = VisualRegressionService()
        
    async def run_visual_tests(
        self, 
        url: str, 
        page_html: str,
        homepage_html: Optional[str] = None
    ) -> Dict[str, List[Dict]]:
        results = {
            'layout_issues': [],
            'image_quality_issues': [],
            'flickering_issues': [],
            'typography_issues': []
        }
        
        async with PlaywrightService() as pw:
            layout_task = self._check_responsive_layout(pw, url)
            image_quality_task = self._check_image_quality(pw, url, page_html)
            flickering_task = self._check_flickering(pw, url)
            
            layout_issues, image_issues, flickering_issues = await asyncio.gather(
                layout_task,
                image_quality_task,
                flickering_task,
                return_exceptions=True
            )
            
            if not isinstance(layout_issues, Exception):
                results['layout_issues'] = layout_issues
            else:
                logger.error(f"Layout check failed: {layout_issues}")
                
            if not isinstance(image_issues, Exception):
                results['image_quality_issues'] = image_issues
            else:
                logger.error(f"Image quality check failed: {image_issues}")
                
            if not isinstance(flickering_issues, Exception):
                results['flickering_issues'] = flickering_issues
            else:
                logger.error(f"Flickering check failed: {flickering_issues}")
        
        if homepage_html:
            typo_issues = await self._check_typography_consistency(page_html, homepage_html, url)
            results['typography_issues'] = typo_issues
        
        return results
    
    async def _check_responsive_layout(self, pw: PlaywrightService, url: str) -> List[Dict]:
        issues = []
        
        viewports = ViewportConfig.all()
        screenshots = {}
        
        for viewport in viewports:
            try:
                layout_problems = await pw.detect_layout_issues(url, viewport)
                
                for problem in layout_problems[:5]:
                    issues.append({
                        'page_url': url,
                        'viewport': viewport['name'],
                        'issue_type': problem['type'],
                        'element': problem.get('selector', 'unknown'),
                        'details': f"Element width {problem.get('width', 'N/A')} exceeds viewport width {problem.get('viewport', 'N/A')}",
                        'severity': 'high' if viewport['name'] == 'mobile' else 'medium'
                    })
                    
                filepath, checksum = await pw.capture_screenshot(url, viewport, full_page=False)
                screenshots[viewport['name']] = filepath
                
            except Exception as e:
                logger.error(f"Layout check failed for {viewport['name']}: {e}")
        
        if len(screenshots) >= 2:
            viewports_list = list(screenshots.keys())
            for i in range(len(viewports_list) - 1):
                try:
                    viewport1 = viewports_list[i]
                    viewport2 = viewports_list[i + 1]
                    
                    diff_pct, _ = self.visual_regression.compare_images(
                        screenshots[viewport1],
                        screenshots[viewport2]
                    )
                    
                    if diff_pct > 50:
                        issues.append({
                            'page_url': url,
                            'viewport': f"{viewport1} vs {viewport2}",
                            'issue_type': 'significant_layout_change',
                            'element': 'page',
                            'details': f"Layout differs by {diff_pct:.1f}% between viewports",
                            'severity': 'medium'
                        })
                except Exception as e:
                    logger.error(f"Screenshot comparison failed: {e}")
        
        return issues
    
    async def _check_image_quality(self, pw: PlaywrightService, url: str, page_html: str) -> List[Dict]:
        issues = []
        
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(page_html, 'html.parser')
            
            images = soup.find_all('img', src=True)[:10]
            
            for img in images:
                src = img.get('src', '')
                alt = img.get('alt', '')
                
                if not src or src.startswith('data:'):
                    continue
                
                try:
                    if src.startswith('http'):
                        full_url = src
                    elif src.startswith('//'):
                        full_url = 'https:' + src
                    else:
                        from urllib.parse import urljoin
                        full_url = urljoin(url, src)
                    
                    analysis = await self.ai_utils.analyze_image_quality(full_url, url)
                    
                    if not analysis.get('is_high_quality', True):
                        issues.append({
                            'page_url': url,
                            'image_url': full_url,
                            'issue_type': 'low_quality_image',
                            'quality_score': analysis.get('quality_score', 0),
                            'problems': analysis.get('issues', []),
                            'recommendation': analysis.get('recommendation', 'Consider replacing with higher quality image'),
                            'severity': 'high' if analysis.get('quality_score', 0) < 40 else 'medium'
                        })
                        
                except Exception as e:
                    logger.error(f"Image quality analysis failed for {src}: {e}")
                    
        except Exception as e:
            logger.error(f"Image quality check failed: {e}")
        
        return issues
    
    async def _check_flickering(self, pw: PlaywrightService, url: str) -> List[Dict]:
        issues = []
        
        try:
            viewport = ViewportConfig.DESKTOP
            
            screenshots = []
            for i in range(3):
                filepath, _ = await pw.capture_screenshot(url, viewport, full_page=False)
                screenshots.append(filepath)
                await asyncio.sleep(1)
            
            diffs = []
            for i in range(len(screenshots) - 1):
                diff_pct, _ = self.visual_regression.compare_images(
                    screenshots[i],
                    screenshots[i + 1]
                )
                diffs.append(diff_pct)
            
            avg_diff = sum(diffs) / len(diffs) if diffs else 0
            
            if avg_diff > 5:
                issues.append({
                    'page_url': url,
                    'issue_type': 'flickering_detected',
                    'avg_change': round(avg_diff, 2),
                    'details': f"Page content changes by {avg_diff:.1f}% over time - possible animation or loading issues",
                    'severity': 'high' if avg_diff > 15 else 'medium'
                })
                
        except Exception as e:
            logger.error(f"Flickering detection failed: {e}")
        
        return issues
    
    async def _check_typography_consistency(
        self, 
        page_html: str, 
        homepage_html: str,
        page_url: str
    ) -> List[Dict]:
        issues = []
        
        try:
            page_fonts = self._extract_fonts(page_html)
            homepage_fonts = self._extract_fonts(homepage_html)
            
            if not homepage_fonts:
                return issues
            
            primary_font = homepage_fonts[0] if homepage_fonts else None
            
            if page_fonts and primary_font:
                if page_fonts[0] != primary_font:
                    issues.append({
                        'page_url': page_url,
                        'issue_type': 'inconsistent_font_family',
                        'expected': primary_font,
                        'found': page_fonts[0],
                        'details': f"Primary font differs from homepage ({primary_font})",
                        'severity': 'medium'
                    })
            
            unusual_fonts = [f for f in page_fonts if f not in homepage_fonts]
            if len(unusual_fonts) > 2:
                issues.append({
                    'page_url': page_url,
                    'issue_type': 'too_many_fonts',
                    'fonts': unusual_fonts[:5],
                    'details': f"Page uses {len(unusual_fonts)} fonts not on homepage - inconsistent branding",
                    'severity': 'low'
                })
            
            page_spacing = self._extract_spacing(page_html)
            homepage_spacing = self._extract_spacing(homepage_html)
            
            if page_spacing and homepage_spacing:
                spacing_diff = abs(page_spacing - homepage_spacing)
                if spacing_diff > 10:
                    issues.append({
                        'page_url': page_url,
                        'issue_type': 'inconsistent_spacing',
                        'page_spacing': page_spacing,
                        'homepage_spacing': homepage_spacing,
                        'details': f"Line height differs by {spacing_diff}px from homepage standard",
                        'severity': 'low'
                    })
                    
        except Exception as e:
            logger.error(f"Typography consistency check failed: {e}")
        
        return issues
    
    def _extract_fonts(self, html: str) -> List[str]:
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(html, 'html.parser')
            
            fonts = []
            
            for style_tag in soup.find_all('style'):
                style_content = style_tag.string or ''
                if 'font-family' in style_content:
                    import re
                    matches = re.findall(r'font-family:\s*([^;}\n]+)', style_content)
                    fonts.extend(matches)
            
            for link in soup.find_all('link', href=True):
                if 'fonts.googleapis.com' in link.get('href', ''):
                    href = link['href']
                    import re
                    font_match = re.search(r'family=([^&:]+)', href)
                    if font_match:
                        fonts.append(font_match.group(1).replace('+', ' '))
            
            cleaned_fonts = []
            for font in fonts:
                font = font.strip().strip('"\'').split(',')[0].strip()
                if font and font not in ['inherit', 'initial', 'unset']:
                    cleaned_fonts.append(font)
            
            font_counts = Counter(cleaned_fonts)
            return [font for font, _ in font_counts.most_common(5)]
            
        except Exception as e:
            logger.error(f"Font extraction failed: {e}")
            return []
    
    def _extract_spacing(self, html: str) -> float:
        try:
            from bs4 import BeautifulSoup
            import re
            soup = BeautifulSoup(html, 'html.parser')
            
            spacings = []
            
            for style_tag in soup.find_all('style'):
                style_content = style_tag.string or ''
                if 'line-height' in style_content:
                    matches = re.findall(r'line-height:\s*(\d+(?:\.\d+)?)', style_content)
                    spacings.extend([float(m) for m in matches])
            
            return sum(spacings) / len(spacings) if spacings else 0
            
        except Exception as e:
            logger.error(f"Spacing extraction failed: {e}")
            return 0
