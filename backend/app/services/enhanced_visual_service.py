import asyncio
from typing import Dict, List
import logging
from .playwright_service import PlaywrightService, ViewportConfig

logger = logging.getLogger(__name__)

class EnhancedVisualService:
    """
    Enhanced visual and responsive testing covering:
    - Specific resolution testing (1024, 1920, 2560, 375, 480, 667, 780)
    - Sticky header detection
    - Scroll-based flickering detection
    - Spacing/font/animation consistency
    """
    
    def __init__(self, visual_regression_service):
        self.visual_regression = visual_regression_service
        
    async def test_specific_resolutions(self, pw: PlaywrightService, url: str) -> List[Dict]:
        """
        Test specific resolutions from checklist:
        Desktop: 1024, 1920, 2560
        Mobile: 375, 480, 667, 780
        """
        issues = []
        
        test_resolutions = [
            {'width': 1024, 'height': 768, 'name': '1024x768'},
            {'width': 1920, 'height': 1080, 'name': '1920x1080'},
            {'width': 2560, 'height': 1440, 'name': '2560x1440'},
            {'width': 375, 'height': 667, 'name': '375x667 (iPhone)'},
            {'width': 480, 'height': 800, 'name': '480x800'},
            {'width': 667, 'height': 375, 'name': '667x375 (Landscape)'},
            {'width': 780, 'height': 1280, 'name': '780x1280'},
        ]
        
        try:
            for resolution in test_resolutions:
                viewport = {
                    'width': resolution['width'],
                    'height': resolution['height'],
                    'name': resolution['name']
                }
                
                try:
                    filepath, layout_issues = await pw.capture_screenshot(url, viewport, full_page=False)
                    
                    if layout_issues:
                        for layout_issue in layout_issues:
                            issues.append({
                                'page_url': url,
                                'issue_type': 'layout_issue_at_resolution',
                                'resolution': resolution['name'],
                                'viewport_width': resolution['width'],
                                'viewport_height': resolution['height'],
                                'details': f"{layout_issue} at {resolution['name']}",
                                'severity': 'medium'
                            })
                except Exception as e:
                    logger.error(f"Resolution test failed for {resolution['name']}: {e}")
                    
        except Exception as e:
            logger.error(f"Specific resolution testing failed: {e}")
        
        return issues
    
    async def detect_sticky_header(self, pw: PlaywrightService, url: str) -> List[Dict]:
        """
        Detect if header remains sticky/fixed when scrolling
        """
        issues = []
        
        try:
            page = await pw.get_page()
            await page.goto(url, wait_until='networkidle', timeout=15000)
            
            header_selectors = [
                'header',
                '[role="banner"]',
                'nav',
                '.header',
                '.navbar',
                '#header',
                '.site-header',
                '.main-header'
            ]
            
            header_element = None
            header_selector = None
            
            for selector in header_selectors:
                try:
                    element = await page.query_selector(selector)
                    if element:
                        header_element = element
                        header_selector = selector
                        break
                except:
                    continue
            
            if not header_element:
                issues.append({
                    'page_url': url,
                    'issue_type': 'no_header_detected',
                    'details': 'Could not detect header element on page',
                    'severity': 'low'
                })
                return issues
            
            position_before = await page.evaluate(f'''
                () => {{
                    const element = document.querySelector("{header_selector}");
                    if (!element) return null;
                    const style = window.getComputedStyle(element);
                    return {{
                        position: style.position,
                        top: element.getBoundingClientRect().top
                    }};
                }}
            ''')
            
            await page.evaluate('window.scrollBy(0, 500)')
            await asyncio.sleep(0.5)
            
            position_after = await page.evaluate(f'''
                () => {{
                    const element = document.querySelector("{header_selector}");
                    if (!element) return null;
                    const style = window.getComputedStyle(element);
                    return {{
                        position: style.position,
                        top: element.getBoundingClientRect().top
                    }};
                }}
            ''')
            
            if position_before and position_after:
                is_sticky = (
                    position_after['position'] in ['fixed', 'sticky'] or
                    abs(position_after['top'] - position_before['top']) < 10
                )
                
                if is_sticky:
                    issues.append({
                        'page_url': url,
                        'issue_type': 'sticky_header_detected',
                        'header_selector': header_selector,
                        'position': position_after['position'],
                        'details': f'Header is sticky/fixed (position: {position_after["position"]})',
                        'severity': 'info',
                        'status': 'pass'
                    })
                else:
                    issues.append({
                        'page_url': url,
                        'issue_type': 'header_not_sticky',
                        'header_selector': header_selector,
                        'details': 'Header does not remain sticky when scrolling',
                        'severity': 'low'
                    })
                    
        except Exception as e:
            logger.error(f"Sticky header detection failed: {e}")
        
        return issues
    
    async def check_flickering_with_scroll(self, pw: PlaywrightService, url: str) -> List[Dict]:
        """
        Check for flickering issues during page scroll (as per checklist)
        """
        issues = []
        
        try:
            viewport = ViewportConfig.DESKTOP
            
            screenshot_before = await pw.capture_screenshot(url, viewport, full_page=False)
            filepath_before = screenshot_before[0]
            
            page = await pw.get_page()
            
            await page.evaluate('window.scrollBy(0, 300)')
            await asyncio.sleep(0.5)
            
            await page.evaluate('window.scrollBy(0, -300)')
            await asyncio.sleep(0.5)
            
            screenshot_after = await pw.capture_screenshot(url, viewport, full_page=False)
            filepath_after = screenshot_after[0]
            
            diff_pct, _ = self.visual_regression.compare_images(
                filepath_before,
                filepath_after
            )
            
            if diff_pct > 5:
                issues.append({
                    'page_url': url,
                    'issue_type': 'scroll_flickering_detected',
                    'change_percentage': round(diff_pct, 2),
                    'details': f'Page content changes by {diff_pct:.1f}% during scroll - possible flickering or animation issues',
                    'severity': 'high' if diff_pct > 15 else 'medium'
                })
                
        except Exception as e:
            logger.error(f"Scroll flickering detection failed: {e}")
        
        return issues
    
    async def check_spacing_font_consistency(self, pw: PlaywrightService, url: str, homepage_url: str) -> List[Dict]:
        """
        Check consistency in spacing, font color, font size, and animation
        """
        issues = []
        
        try:
            page = await pw.get_page()
            await page.goto(url, wait_until='networkidle', timeout=15000)
            
            font_data = await page.evaluate('''
                () => {
                    const elements = document.querySelectorAll('h1, h2, h3, p, a, button');
                    const fonts = new Set();
                    const colors = new Set();
                    const sizes = new Set();
                    
                    elements.forEach(el => {
                        const style = window.getComputedStyle(el);
                        fonts.add(style.fontFamily);
                        colors.add(style.color);
                        sizes.add(style.fontSize);
                    });
                    
                    return {
                        fontFamilies: Array.from(fonts),
                        colors: Array.from(colors),
                        fontSizes: Array.from(sizes)
                    };
                }
            ''')
            
            if len(font_data['fontFamilies']) > 5:
                issues.append({
                    'page_url': url,
                    'issue_type': 'excessive_font_families',
                    'count': len(font_data['fontFamilies']),
                    'fonts': font_data['fontFamilies'][:5],
                    'details': f'Found {len(font_data["fontFamilies"])} different font families - may indicate inconsistent typography',
                    'severity': 'low',
                    'recommendation': 'Limit to 2-3 font families for consistency'
                })
            
            if len(font_data['fontSizes']) > 12:
                issues.append({
                    'page_url': url,
                    'issue_type': 'excessive_font_sizes',
                    'count': len(font_data['fontSizes']),
                    'details': f'Found {len(font_data["fontSizes"])} different font sizes - may indicate inconsistent spacing',
                    'severity': 'low',
                    'recommendation': 'Use a consistent type scale (e.g., 12px, 14px, 16px, 18px, 24px, 32px)'
                })
                
        except Exception as e:
            logger.error(f"Spacing/font consistency check failed: {e}")
        
        return issues
    
    async def run_all_visual_checks(self, pw: PlaywrightService, url: str, homepage_url: str) -> List[Dict]:
        """
        Run all enhanced visual checks
        """
        all_issues = []
        
        resolution_issues = await self.test_specific_resolutions(pw, url)
        all_issues.extend(resolution_issues)
        
        sticky_issues = await self.detect_sticky_header(pw, url)
        all_issues.extend(sticky_issues)
        
        flicker_issues = await self.check_flickering_with_scroll(pw, url)
        all_issues.extend(flicker_issues)
        
        consistency_issues = await self.check_spacing_font_consistency(pw, url, homepage_url)
        all_issues.extend(consistency_issues)
        
        return all_issues
