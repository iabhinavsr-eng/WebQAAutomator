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
        Validate logo is present on homepage using comprehensive detection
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
            '.brand img',
            '.navbar-brand img',
            '.header-logo img',
            '[class*="brand"] img',
            'header img:first-of-type',
            'nav img:first-of-type',
            '.header img:first-of-type',
            '#header img:first-of-type',
        ]
        
        logo_found = False
        logo_details = None
        
        for selector in logo_selectors:
            try:
                elements = soup.select(selector)
                if elements:
                    logo_found = True
                    logo_details = elements[0].get('src', 'found')
                    break
            except:
                continue
        
        if not logo_found:
            header = soup.find(['header', 'nav']) or soup.find(class_=lambda x: x and ('header' in str(x).lower() or 'nav' in str(x).lower()))
            if header:
                first_img = header.find('img')
                if first_img:
                    logo_found = True
                    logo_details = first_img.get('src', 'found in header')
        
        if not logo_found:
            home_links = soup.find_all('a', href=['/', url, '#'])
            for link in home_links:
                img = link.find('img')
                if img:
                    logo_found = True
                    logo_details = img.get('src', 'found in home link')
                    break
        
        if not logo_found:
            svg_logos = soup.select('svg[class*="logo" i], svg[id*="logo" i], .logo svg, header svg, nav svg')
            if svg_logos:
                logo_found = True
                logo_details = 'SVG logo found'
        
        if not logo_found:
            issues.append({
                'page_url': url,
                'issue_type': 'missing_logo',
                'details': 'Logo not detected on homepage - checked header, nav, and common selectors',
                'severity': 'high',
                'recommendation': 'Ensure logo image is in header/nav area or has alt/class/id containing "logo"'
            })
        else:
            issues.append({
                'page_url': url,
                'issue_type': 'logo_detected',
                'details': f'Logo found on homepage: {str(logo_details)[:50]}',
                'severity': 'info',
                'status': 'pass'
            })
        
        return issues
    
    def check_favicon(self, html: str, url: str) -> List[Dict]:
        """
        Validate favicon exists using comprehensive detection
        """
        issues = []
        soup = BeautifulSoup(html, 'html.parser')
        
        favicon_found = False
        favicon_links = []
        
        link_tags = soup.find_all('link', rel=True)
        for tag in link_tags:
            rel = tag.get('rel', [])
            if isinstance(rel, str):
                rel = [rel]
            rel_str = ' '.join(rel).lower()
            
            if any(icon_type in rel_str for icon_type in ['icon', 'shortcut', 'apple-touch-icon', 'mask-icon']):
                href = tag.get('href', '')
                if href:
                    favicon_found = True
                    favicon_links.append(href)
        
        if not favicon_found:
            meta_tags = soup.find_all('meta', attrs={'name': lambda x: x and 'icon' in x.lower()})
            for meta in meta_tags:
                content = meta.get('content', '')
                if content:
                    favicon_found = True
                    favicon_links.append(content)
        
        if not favicon_found:
            from urllib.parse import urlparse
            parsed = urlparse(url)
            base_url = f"{parsed.scheme}://{parsed.netloc}"
            issues.append({
                'page_url': url,
                'issue_type': 'missing_favicon',
                'details': 'Favicon not detected - no <link rel="icon"> or apple-touch-icon found',
                'severity': 'medium',
                'recommendation': f'Add <link rel="icon" href="/favicon.ico"> to <head>. Also check if {base_url}/favicon.ico exists.'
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
        Flags images appearing on 2+ different pages (excluding common elements)
        """
        issues = []
        
        skip_keywords = [
            'logo', 'icon', 'favicon', 'social', 'facebook', 'twitter', 'linkedin',
            'instagram', 'youtube', 'footer', 'header', 'nav', 'menu', 'arrow',
            'button', 'badge', 'sprite', 'pixel', 'tracking', 'analytics'
        ]
        
        duplicates = {src: pages for src, pages in self.all_images.items() if len(pages) >= 2}
        
        if duplicates:
            sorted_duplicates = sorted(duplicates.items(), key=lambda x: len(x[1]), reverse=True)
            
            for src, pages in sorted_duplicates[:15]:
                src_lower = src.lower()
                if any(keyword in src_lower for keyword in skip_keywords):
                    continue
                
                if len(src) < 20 or 'data:' in src:
                    continue
                
                unique_pages = list(set(pages))
                if len(unique_pages) < 2:
                    continue
                
                issues.append({
                    'page_url': unique_pages[0],
                    'issue_type': 'duplicate_image',
                    'image_src': src.split('/')[-1][:60] if '/' in src else src[:60],
                    'full_src': src,
                    'appears_on_pages': len(unique_pages),
                    'sample_pages': unique_pages[:5],
                    'details': f'Same image appears on {len(unique_pages)} different pages - may be duplicate promo/banner image',
                    'severity': 'medium' if len(unique_pages) >= 3 else 'low',
                    'recommendation': 'Each page should have unique, relevant imagery. Check if this is intentional (e.g., lead magnet) or a duplicate.'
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
