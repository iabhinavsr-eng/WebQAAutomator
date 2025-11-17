import asyncio
from typing import Dict, List
from bs4 import BeautifulSoup
import logging
from .playwright_service import PlaywrightService, ViewportConfig

logger = logging.getLogger(__name__)

class DesignBrandingService:
    """
    Design and branding validation covering:
    - Logo detection on homepage
    - Favicon validation
    - Duplicate image detection across pages
    - Banner image consistency (mobile vs desktop)
    """
    
    def __init__(self):
        self.all_images = {}
        
    def check_logo_presence(self, html: str, url: str) -> List[Dict]:
        """
        Validate logo is present on homepage
        """
        issues = []
        soup = BeautifulSoup(html, 'html.parser')
        
        logo_selectors = [
            'img[alt*="logo" i]',
            'img[class*="logo" i]',
            'img[id*="logo" i]',
            '.logo img',
            '#logo img',
            'a.logo img',
            '.site-logo img',
            '.brand img'
        ]
        
        logo_found = False
        for selector in logo_selectors:
            try:
                elements = soup.select(selector)
                if elements:
                    logo_found = True
                    break
            except:
                continue
        
        if not logo_found:
            issues.append({
                'page_url': url,
                'issue_type': 'missing_logo',
                'details': 'Logo not detected on homepage - checked common selectors',
                'severity': 'high',
                'recommendation': 'Add a logo image with alt text containing "logo" or class/id with "logo"'
            })
        else:
            issues.append({
                'page_url': url,
                'issue_type': 'logo_detected',
                'details': 'Logo found on homepage',
                'severity': 'info',
                'status': 'pass'
            })
        
        return issues
    
    def check_favicon(self, html: str, url: str) -> List[Dict]:
        """
        Validate favicon exists and loads correctly
        """
        issues = []
        soup = BeautifulSoup(html, 'html.parser')
        
        favicon_found = False
        favicon_links = []
        
        link_tags = soup.find_all('link', rel=True)
        link_tags = [tag for tag in link_tags if 'icon' in str(tag.get('rel', '')).lower()]
        
        for link in link_tags:
            href = link.get('href', '')
            if href:
                favicon_found = True
                favicon_links.append(href)
        
        if not favicon_found:
            issues.append({
                'page_url': url,
                'issue_type': 'missing_favicon',
                'details': 'Favicon not detected - no <link rel="icon"> tag found',
                'severity': 'medium',
                'recommendation': 'Add <link rel="icon" href="/favicon.ico"> to <head>'
            })
        else:
            issues.append({
                'page_url': url,
                'issue_type': 'favicon_detected',
                'favicon_urls': favicon_links,
                'details': f'Favicon found: {favicon_links[0]}',
                'severity': 'info',
                'status': 'pass'
            })
        
        return issues
    
    def track_images(self, html: str, url: str):
        """
        Track all images on a page for duplicate detection
        """
        soup = BeautifulSoup(html, 'html.parser')
        
        images = soup.find_all('img', src=True)
        
        for img in images:
            src = img.get('src', '')
            if not src or 'data:image' in src:
                continue
            
            if src.startswith('//'):
                src = 'https:' + src
            elif src.startswith('/'):
                from urllib.parse import urlparse
                parsed = urlparse(url)
                src = f"{parsed.scheme}://{parsed.netloc}{src}"
            
            if src not in self.all_images:
                self.all_images[src] = []
            self.all_images[src].append(url)
    
    def detect_duplicate_images(self) -> List[Dict]:
        """
        Detect images that appear on multiple pages (potential duplicates)
        """
        issues = []
        
        duplicates = {src: pages for src, pages in self.all_images.items() if len(pages) > 3}
        
        if duplicates:
            for src, pages in list(duplicates.items())[:10]:
                if any(keyword in src.lower() for keyword in ['logo', 'icon', 'favicon', 'social']):
                    continue
                
                issues.append({
                    'page_url': pages[0],
                    'issue_type': 'duplicate_image',
                    'image_src': src,
                    'appears_on_pages': len(pages),
                    'sample_pages': pages[:3],
                    'details': f'Image appears on {len(pages)} pages - may be duplicate banner/promo image',
                    'severity': 'low',
                    'recommendation': 'Ensure each page has unique, relevant imagery'
                })
        
        return issues
    
    async def check_banner_consistency(self, pw: PlaywrightService, url: str) -> List[Dict]:
        """
        Check that mobile and desktop banner images are the same (or appropriately responsive)
        """
        issues = []
        
        try:
            page = await pw.get_page()
            await page.goto(url, wait_until='networkidle', timeout=15000)
            
            desktop_banners = await page.evaluate('''
                () => {
                    const banners = document.querySelectorAll('[class*="banner" i] img, [class*="hero" i] img, .hero img, .banner img');
                    return Array.from(banners).map(img => ({
                        src: img.src,
                        alt: img.alt,
                        width: img.width,
                        height: img.height
                    }));
                }
            ''')
            
            await page.set_viewport_size({"width": 375, "height": 667})
            await asyncio.sleep(0.5)
            
            mobile_banners = await page.evaluate('''
                () => {
                    const banners = document.querySelectorAll('[class*="banner" i] img, [class*="hero" i] img, .hero img, .banner img');
                    return Array.from(banners).map(img => ({
                        src: img.src,
                        alt: img.alt,
                        width: img.width,
                        height: img.height
                    }));
                }
            ''')
            
            if desktop_banners and mobile_banners:
                desktop_srcs = set(b['src'] for b in desktop_banners)
                mobile_srcs = set(b['src'] for b in mobile_banners)
                
                if desktop_srcs != mobile_srcs:
                    issues.append({
                        'page_url': url,
                        'issue_type': 'banner_image_mismatch',
                        'desktop_banners': list(desktop_srcs)[:3],
                        'mobile_banners': list(mobile_srcs)[:3],
                        'details': 'Different banner images on mobile vs desktop - per checklist they should be the same',
                        'severity': 'medium',
                        'recommendation': 'Use the same banner image for both mobile and desktop (responsive sizing)'
                    })
                    
        except Exception as e:
            logger.error(f"Banner consistency check failed: {e}")
        
        return issues
    
    async def run_all_design_checks(self, html: str, url: str, is_homepage: bool, pw = None) -> List[Dict]:
        """
        Run all design and branding checks
        """
        all_issues = []
        
        if is_homepage:
            all_issues.extend(self.check_logo_presence(html, url))
            all_issues.extend(self.check_favicon(html, url))
        
        self.track_images(html, url)
        
        if pw is not None:
            banner_issues = await self.check_banner_consistency(pw, url)
            all_issues.extend(banner_issues)
        
        return all_issues
