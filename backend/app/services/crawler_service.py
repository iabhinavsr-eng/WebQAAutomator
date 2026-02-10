import aiohttp
import asyncio
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from typing import Set, List, Dict
from ..models.site import CheckCategory, CheckStatus, Severity
from .alt_text_analyzer import AltTextAnalyzer
from .ai_utils import AIUtilsService
from .brand_consistency_service import BrandConsistencyService
from .tracking_validation_service import TrackingValidationService
from .navigation_service import NavigationService
from .image_classifier import ImageClassifier, ImageIntent, SemanticRole, FilenameType

class CrawlerService:
    def __init__(self, base_url: str, max_pages: int = 100, progress_callback=None):
        self.base_url = base_url.rstrip('/')
        self.max_pages = max_pages
        self.visited_urls: Set[str] = set()
        self.queued_urls: Set[str] = set()
        self.to_visit: List[str] = [self.base_url]
        self.queued_urls.add(self.base_url)
        self.results: List[Dict] = []
        self.pages_crawled = 0
        self.progress_callback = progress_callback
        self._estimated_total = 0
        self.alt_analyzer = None
        self.images_to_analyze: List[Dict] = []
        self.pages_data: List[Dict] = []
        self.nav_service = NavigationService(base_url)
        self.page_metadata: Dict[str, Dict] = {}
        self.image_classifier = ImageClassifier()
        
        parsed = urlparse(self.base_url)
        self.domain = parsed.netloc
        
    async def fetch_page(self, session: aiohttp.ClientSession, url: str):
        """Fetch a single page"""
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10), allow_redirects=True) as response:
                if response.status == 404:
                    self.results.append({
                        'category': CheckCategory.DEVELOPMENT,
                        'check_name': '404 Error',
                        'status': CheckStatus.FAIL,
                        'severity': Severity.HIGH,
                        'page_url': url,
                        'details': f'Page returned 404 Not Found'
                    })
                    return None, []
                
                if response.status >= 500:
                    self.results.append({
                        'category': CheckCategory.DEVELOPMENT,
                        'check_name': 'Server Error',
                        'status': CheckStatus.FAIL,
                        'severity': Severity.CRITICAL,
                        'page_url': url,
                        'details': f'Server error: {response.status}'
                    })
                    return None, []
                
                if url != str(response.url):
                    self.results.append({
                        'category': CheckCategory.DEVELOPMENT,
                        'check_name': 'Redirect',
                        'status': CheckStatus.WARNING,
                        'severity': Severity.LOW,
                        'page_url': url,
                        'details': f'Redirects to {response.url}'
                    })
                
                content_type = response.headers.get('Content-Type', '')
                if 'text/html' not in content_type:
                    return None, []
                
                html = await response.text()
                return html, self.extract_links(html, url)
                
        except asyncio.TimeoutError:
            self.results.append({
                'category': CheckCategory.PERFORMANCE,
                'check_name': 'Page Timeout',
                'status': CheckStatus.FAIL,
                'severity': Severity.HIGH,
                'page_url': url,
                'details': 'Page took more than 10 seconds to load'
            })
            return None, []
        except Exception as e:
            self.results.append({
                'category': CheckCategory.DEVELOPMENT,
                'check_name': 'Fetch Error',
                'status': CheckStatus.FAIL,
                'severity': Severity.MEDIUM,
                'page_url': url,
                'details': f'Error: {str(e)}'
            })
            return None, []
    
    def is_url_trap(self, url: str) -> bool:
        """Detect infinite URL loops (e.g., /cart/cart/cart/...)"""
        parsed = urlparse(url)
        path = parsed.path
        
        # Check for repeating path segments
        segments = [s for s in path.split('/') if s]
        if len(segments) > 5:
            # Check if any segment repeats more than 2 times
            from collections import Counter
            segment_counts = Counter(segments)
            for segment, count in segment_counts.items():
                if count > 2:
                    return True
        
        # Check URL length (trap URLs tend to get very long)
        if len(url) > 300:
            return True
        
        return False
    
    def extract_links(self, html: str, base_url: str) -> List[str]:
        """Extract all links from HTML"""
        soup = BeautifulSoup(html, 'html.parser')
        links = []
        
        skip_extensions = {'.pdf', '.jpg', '.jpeg', '.png', '.gif', '.svg', '.webp',
                          '.mp4', '.mp3', '.zip', '.doc', '.docx', '.xls', '.xlsx',
                          '.css', '.js', '.xml', '.json', '.ico', '.woff', '.woff2', '.ttf'}
        skip_path_segments = {'wp-admin', 'wp-login', 'cart', 'checkout', 'account',
                              'login', 'register', 'feed', 'trackback', 'xmlrpc',
                              'wp-json', 'wp-content/uploads'}
        
        for link in soup.find_all('a', href=True):
            href = link['href']
            full_url = urljoin(base_url, href)
            
            parsed = urlparse(full_url)
            if parsed.netloc == self.domain and parsed.scheme in ['http', 'https']:
                clean_url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
                
                path_lower = parsed.path.lower()
                if any(path_lower.endswith(ext) for ext in skip_extensions):
                    continue
                if any(seg in path_lower for seg in skip_path_segments):
                    continue
                
                if self.is_url_trap(clean_url):
                    continue
                    
                if clean_url not in self.visited_urls and clean_url not in self.queued_urls:
                    links.append(clean_url)
                    self.queued_urls.add(clean_url)
        
        return links
    
    def analyze_page(self, html: str, url: str):
        """Analyze page for SEO and content issues"""
        soup = BeautifulSoup(html, 'html.parser')
        
        title = soup.find('title')
        if not title or not title.string.strip():
            self.results.append({
                'category': CheckCategory.SEO,
                'check_name': 'Missing Title',
                'status': CheckStatus.FAIL,
                'severity': Severity.HIGH,
                'page_url': url,
                'details': 'Page is missing a title tag'
            })
        
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        if not meta_desc or not meta_desc.get('content', '').strip():
            self.results.append({
                'category': CheckCategory.SEO,
                'check_name': 'Missing Meta Description',
                'status': CheckStatus.FAIL,
                'severity': Severity.MEDIUM,
                'page_url': url,
                'details': 'Page is missing meta description'
            })
        
        # Check for robots meta tag (noindex, nofollow, nocrawl)
        robots_meta = soup.find('meta', attrs={'name': 'robots'})
        if robots_meta:
            robots_content = robots_meta.get('content', '').lower()
            directives = []
            if 'noindex' in robots_content:
                directives.append('noindex')
            if 'nofollow' in robots_content:
                directives.append('nofollow')
            if 'none' in robots_content:
                directives.append('none (blocks all)')
            if 'noarchive' in robots_content:
                directives.append('noarchive')
            if 'nosnippet' in robots_content:
                directives.append('nosnippet')
            if directives:
                self.results.append({
                    'category': CheckCategory.SEO,
                    'check_name': 'Robots Meta Tag Restrictions',
                    'status': CheckStatus.WARNING,
                    'severity': Severity.HIGH,
                    'page_url': url,
                    'details': f'Page has robots meta directives: {", ".join(directives)} | Full: {robots_content}'
                })
        
        h1_tags = soup.find_all('h1')
        if len(h1_tags) == 0:
            self.results.append({
                'category': CheckCategory.CONTENT,
                'check_name': 'Missing H1',
                'status': CheckStatus.FAIL,
                'severity': Severity.MEDIUM,
                'page_url': url,
                'details': 'Page has no H1 heading'
            })
        elif len(h1_tags) > 1:
            self.results.append({
                'category': CheckCategory.CONTENT,
                'check_name': 'Multiple H1s',
                'status': CheckStatus.WARNING,
                'severity': Severity.LOW,
                'page_url': url,
                'details': f'Page has {len(h1_tags)} H1 tags (recommended: 1)'
            })
        
        images = soup.find_all('img')
        page_text = soup.get_text()[:500]
        
        for img in images:
            img_src = img.get('src', '')
            
            skip_domains = ['facebook.com', 'fbcdn.net', 'twitter.com', 'linkedin.com', 
                          'google-analytics.com', 'doubleclick.net', 'googletagmanager.com']
            if any(domain in img_src for domain in skip_domains):
                continue
            
            if img_src:
                if img_src.startswith('http'):
                    full_img_src = img_src
                else:
                    full_img_src = urljoin(url, img_src)
            else:
                full_img_src = 'Image with no src attribute'
            
            classification = self.image_classifier.classify_image(img, page_text)
            
            alt_text = img.get('alt')
            
            if classification.skip_alt_check:
                if alt_text is None or alt_text.strip() == '':
                    self.results.append({
                        'category': CheckCategory.ACCESSIBILITY,
                        'check_name': 'Decorative Image (No Alt Required)',
                        'status': CheckStatus.PASS,
                        'severity': Severity.LOW,
                        'page_url': url,
                        'details': f'{classification.classification_reason} Image: {full_img_src.split("/")[-1][:50]}'
                    })
            else:
                if alt_text is None or alt_text.strip() == '':
                    self.results.append({
                        'category': CheckCategory.ACCESSIBILITY,
                        'check_name': 'Missing Alt Text',
                        'status': CheckStatus.FAIL,
                        'severity': Severity.HIGH,
                        'page_url': url,
                        'details': f'Missing ALT text on a content image that conveys information. Add a descriptive alt attribute for accessibility. Image: {full_img_src}'
                    })
                else:
                    self.images_to_analyze.append({
                        'alt_text': alt_text,
                        'src': full_img_src,
                        'page_url': url,
                        'classification': classification
                    })
            
            if not classification.skip_filename_check and classification.filename_type == FilenameType.SYSTEM_GENERATED:
                if classification.intent == ImageIntent.CONTENT:
                    img_filename = img_src.split('/')[-1][:50] if img_src else 'unknown'
                    self.results.append({
                        'category': CheckCategory.SEO,
                        'check_name': 'System-Generated Image Filename',
                        'status': CheckStatus.WARNING,
                        'severity': Severity.LOW,
                        'page_url': url,
                        'details': f'Image filename is system-generated ({img_filename}). If this image is search-relevant, a descriptive filename may improve image discoverability.'
                    })
        
        scripts = soup.find_all('script', src=True)
        for script in scripts:
            src = script.get('src', '')
            if src.startswith('http://'):
                self.results.append({
                    'category': CheckCategory.DEVELOPMENT,
                    'check_name': 'Non-HTTPS Asset',
                    'status': CheckStatus.FAIL,
                    'severity': Severity.MEDIUM,
                    'page_url': url,
                    'details': f'Non-HTTPS script: {src}'
                })
        
        canonical = soup.find('link', attrs={'rel': 'canonical'})
        if not canonical:
            self.results.append({
                'category': CheckCategory.SEO,
                'check_name': 'Missing Canonical Tag',
                'status': CheckStatus.FAIL,
                'severity': Severity.MEDIUM,
                'page_url': url,
                'details': 'Page missing canonical tag'
            })
        
        # Content Testing: Detect CTAs
        cta_keywords = ['contact us', 'call us', 'get started', 'schedule', 'request', 'book now', 'get a quote']
        page_text = soup.get_text().lower()
        has_cta = any(keyword in page_text for keyword in cta_keywords)
        if not has_cta:
            buttons = soup.find_all(['button', 'a'])
            button_texts = [btn.get_text().lower() for btn in buttons]
            has_cta = any(any(keyword in text for keyword in cta_keywords) for text in button_texts)
        
        if not has_cta:
            self.results.append({
                'category': CheckCategory.CONTENT,
                'check_name': 'Missing Call-to-Action',
                'status': CheckStatus.WARNING,
                'severity': Severity.LOW,
                'page_url': url,
                'details': 'Page has no clear CTA (Contact Us, Call Us, etc.)'
            })
        
        # Content Testing: Generic link text validation (deduplicated)
        links = soup.find_all('a')
        generic_texts = ['click here', 'read more', 'learn more', 'click', 'here']
        found_generic = {}
        for link in links:
            link_text = link.get_text().strip().lower()
            if link_text in generic_texts:
                found_generic[link_text] = found_generic.get(link_text, 0) + 1
        
        if found_generic:
            generic_summary = ', '.join([f'"{text}" ({count}x)' for text, count in found_generic.items()])
            self.results.append({
                'category': CheckCategory.SEO,
                'check_name': 'Generic Link Text',
                'status': CheckStatus.WARNING,
                'severity': Severity.LOW,
                'page_url': url,
                'details': f'Generic link text found: {generic_summary} - not SEO-friendly'
            })
        
        # Logo & Branding: Check for favicon
        if url == self.base_url:  # Only check on homepage
            favicon = soup.find('link', rel=lambda x: x and 'icon' in x.lower())
            if not favicon:
                self.results.append({
                    'category': CheckCategory.DESIGN,
                    'check_name': 'Missing Favicon',
                    'status': CheckStatus.FAIL,
                    'severity': Severity.LOW,
                    'page_url': url,
                    'details': 'Website missing favicon'
                })
        
        # Forms Testing: Detect forms and check validation
        forms = soup.find_all('form')
        for idx, form in enumerate(forms):
            form_inputs = form.find_all(['input', 'textarea'])
            email_inputs = [inp for inp in form_inputs if inp.get('type') == 'email' or 'email' in inp.get('name', '').lower()]
            
            if email_inputs and not any(inp.get('required') for inp in form_inputs):
                self.results.append({
                    'category': CheckCategory.CONTENT,
                    'check_name': 'Form Missing Validation',
                    'status': CheckStatus.WARNING,
                    'severity': Severity.LOW,
                    'page_url': url,
                    'details': f'Form #{idx+1} has no required field validation'
                })
            
            submit_button = form.find(['button', 'input'], type='submit')
            if not submit_button:
                self.results.append({
                    'category': CheckCategory.CONTENT,
                    'check_name': 'Form Missing Submit Button',
                    'status': CheckStatus.FAIL,
                    'severity': Severity.MEDIUM,
                    'page_url': url,
                    'details': f'Form #{idx+1} has no submit button'
                })
        
        # Google Tag Testing: Check for analytics and tracking
        scripts = soup.find_all('script')
        has_gtm = any('googletagmanager.com/gtm.js' in str(script) for script in scripts)
        has_ga4 = any('gtag/js' in str(script) or 'analytics.js' in str(script) for script in scripts)
        
        if not has_gtm and not has_ga4:
            if url == self.base_url:  # Only report once on homepage
                self.results.append({
                    'category': CheckCategory.DEVELOPMENT,
                    'check_name': 'Missing Analytics Tracking',
                    'status': CheckStatus.WARNING,
                    'severity': Severity.LOW,
                    'page_url': url,
                    'details': 'No Google Analytics or Tag Manager detected'
                })
        
        # SEO: Check for clean URLs (no query parameters or special characters)
        if '?' in url or '#' in url or any(char in url for char in ['%', '&', '=']):
            self.results.append({
                'category': CheckCategory.SEO,
                'check_name': 'Non-SEO-Friendly URL',
                'status': CheckStatus.WARNING,
                'severity': Severity.LOW,
                'page_url': url,
                'details': 'URL contains query parameters or special characters'
            })
        
        # SEO: Check for schema markup and display what's found
        schema_tags = soup.find_all('script', type='application/ld+json')
        if schema_tags:
            import json
            schema_types = []
            for tag in schema_tags:
                try:
                    schema_data = json.loads(tag.string or '{}')
                    if isinstance(schema_data, dict):
                        schema_type = schema_data.get('@type', 'Unknown')
                        schema_types.append(schema_type)
                    elif isinstance(schema_data, list):
                        for item in schema_data:
                            if isinstance(item, dict):
                                schema_types.append(item.get('@type', 'Unknown'))
                except:
                    pass
            if schema_types:
                self.results.append({
                    'category': CheckCategory.SEO,
                    'check_name': 'Schema Markup Found',
                    'status': CheckStatus.PASS,
                    'severity': Severity.LOW,
                    'page_url': url,
                    'details': f'Found {len(schema_types)} schema type(s): {", ".join(schema_types[:5])}'
                })
        elif url == self.base_url:
            self.results.append({
                'category': CheckCategory.SEO,
                'check_name': 'Missing Schema Markup',
                'status': CheckStatus.WARNING,
                'severity': Severity.LOW,
                'page_url': url,
                'details': 'No structured data (schema.org) found'
            })
        
        # Also check for Open Graph and Twitter meta tags
        og_tags = soup.find_all('meta', property=lambda x: x and x.startswith('og:'))
        twitter_tags = soup.find_all('meta', attrs={'name': lambda x: x and x.startswith('twitter:')})
        meta_tags_info = []
        if og_tags:
            og_types = [tag.get('property', '') for tag in og_tags[:5]]
            meta_tags_info.append(f'Open Graph ({len(og_tags)} tags)')
        if twitter_tags:
            meta_tags_info.append(f'Twitter Cards ({len(twitter_tags)} tags)')
        if meta_tags_info:
            self.results.append({
                'category': CheckCategory.SEO,
                'check_name': 'Social Meta Tags',
                'status': CheckStatus.PASS,
                'severity': Severity.LOW,
                'page_url': url,
                'details': f'Found: {", ".join(meta_tags_info)}'
            })
        
        # Store page meta info for display
        title_text = title.string.strip() if title and title.string else 'Missing'
        meta_desc_text = meta_desc.get('content', '').strip() if meta_desc else 'Missing'
        self.results.append({
            'category': CheckCategory.SEO,
            'check_name': 'Page Meta Info',
            'status': CheckStatus.PASS,
            'severity': Severity.LOW,
            'page_url': url,
            'details': f'Title: {title_text[:100]} | Description: {meta_desc_text[:150]}'
        })
        
        # Check for H4/H5 headings (unusual, may indicate heading hierarchy issues)
        h4_tags = soup.find_all('h4')
        h5_tags = soup.find_all('h5')
        if h4_tags or h5_tags:
            h4_count = len(h4_tags)
            h5_count = len(h5_tags)
            heading_info = []
            if h4_count > 0:
                heading_info.append(f'{h4_count} H4')
            if h5_count > 0:
                heading_info.append(f'{h5_count} H5')
            self.results.append({
                'category': CheckCategory.CONTENT,
                'check_name': 'H4/H5 Headings Found',
                'status': CheckStatus.WARNING,
                'severity': Severity.LOW,
                'page_url': url,
                'details': f'Page has {", ".join(heading_info)} tags - verify heading hierarchy is correct'
            })
        
        # Check external links open in new tab
        external_not_new_tab = []
        internal_in_new_tab = []
        for link in links:
            href = link.get('href', '')
            target = (link.get('target', '') or '').strip().lower()
            link_text = link.get_text().strip()[:30]
            
            if not href or href.startswith('#') or href.startswith('javascript:') or href.startswith('mailto:') or href.startswith('tel:'):
                continue
            
            full_url = urljoin(url, href)
            parsed = urlparse(full_url)
            is_external = parsed.netloc and parsed.netloc != self.domain
            
            if is_external and target != '_blank':
                external_not_new_tab.append(f'{link_text} ({href[:50]})')
            elif not is_external and target == '_blank':
                internal_in_new_tab.append(f'{link_text} ({href[:50]})')
        
        if external_not_new_tab:
            self.results.append({
                'category': CheckCategory.DEVELOPMENT,
                'check_name': 'External Link Not Opening in New Tab',
                'status': CheckStatus.WARNING,
                'severity': Severity.LOW,
                'page_url': url,
                'details': f'{len(external_not_new_tab)} external links missing target="_blank": {", ".join(external_not_new_tab[:3])}'
            })
        
        if internal_in_new_tab:
            self.results.append({
                'category': CheckCategory.DEVELOPMENT,
                'check_name': 'Internal Link Opening in New Tab',
                'status': CheckStatus.WARNING,
                'severity': Severity.LOW,
                'page_url': url,
                'details': f'{len(internal_in_new_tab)} internal links should open in same tab: {", ".join(internal_in_new_tab[:3])}'
            })
        
        # Check image format (non-WebP)
        non_webp_images = []
        for img in images:
            img_src = img.get('src', '')
            if not img_src or img_src.startswith('data:'):
                continue
            img_src_lower = img_src.lower()
            if any(ext in img_src_lower for ext in ['.jpg', '.jpeg', '.png', '.gif', '.bmp']):
                non_webp_images.append(img_src.split('/')[-1][:40])
        
        if non_webp_images:
            self.results.append({
                'category': CheckCategory.PERFORMANCE,
                'check_name': 'Non-WebP Images',
                'status': CheckStatus.WARNING,
                'severity': Severity.LOW,
                'page_url': url,
                'details': f'{len(non_webp_images)} images not in WebP format: {", ".join(non_webp_images[:5])}'
            })
        
        # Store images with alt tags for display - only show content images
        for img in images:
            img_src = img.get('src', '')
            alt_text = img.get('alt', '')
            if alt_text and alt_text.strip():
                classification = self.image_classifier.classify_image(img, page_text)
                if classification.intent == ImageIntent.CONTENT:
                    if img_src.startswith('http'):
                        full_img_src = img_src
                    else:
                        full_img_src = urljoin(url, img_src)
                    img_filename = img_src.split('/')[-1][:50] if img_src else 'unknown'
                    self.results.append({
                        'category': CheckCategory.ACCESSIBILITY,
                        'check_name': 'Image Alt Text',
                        'status': CheckStatus.PASS,
                        'severity': Severity.LOW,
                        'page_url': url,
                        'details': f'Image: {img_filename} | Alt: "{alt_text.strip()[:100]}" | SEO Score: {classification.seo_score}/10'
                    })
    
    async def check_sitemap(self, session: aiohttp.ClientSession):
        """Check for sitemap.xml"""
        sitemap_url = f"{self.base_url}/sitemap.xml"
        try:
            async with session.get(sitemap_url, timeout=aiohttp.ClientTimeout(total=5)) as response:
                if response.status == 200:
                    self.results.append({
                        'category': CheckCategory.SEO,
                        'check_name': 'Sitemap Found',
                        'status': CheckStatus.PASS,
                        'severity': Severity.LOW,
                        'page_url': self.base_url,
                        'details': f'Sitemap.xml exists at {sitemap_url}'
                    })
                else:
                    self.results.append({
                        'category': CheckCategory.SEO,
                        'check_name': 'Missing Sitemap',
                        'status': CheckStatus.FAIL,
                        'severity': Severity.MEDIUM,
                        'page_url': self.base_url,
                        'details': 'No sitemap.xml found'
                    })
        except:
            self.results.append({
                'category': CheckCategory.SEO,
                'check_name': 'Missing Sitemap',
                'status': CheckStatus.FAIL,
                'severity': Severity.MEDIUM,
                'page_url': self.base_url,
                'details': 'No sitemap.xml found'
            })
    
    async def check_robots_txt(self, session: aiohttp.ClientSession):
        """Check for robots.txt"""
        robots_url = f"{self.base_url}/robots.txt"
        try:
            async with session.get(robots_url, timeout=aiohttp.ClientTimeout(total=5)) as response:
                if response.status == 200:
                    # Robots.txt found - report it
                    content = await response.text()
                    has_sitemap = 'sitemap' in content.lower()
                    has_disallow = 'disallow' in content.lower()
                    info = []
                    if has_sitemap:
                        info.append('includes sitemap reference')
                    if has_disallow:
                        info.append('has disallow rules')
                    details = f'Robots.txt found at {robots_url}'
                    if info:
                        details += f' ({", ".join(info)})'
                    self.results.append({
                        'category': CheckCategory.SEO,
                        'check_name': 'Robots.txt Found',
                        'status': CheckStatus.PASS,
                        'severity': Severity.LOW,
                        'page_url': self.base_url,
                        'details': details
                    })
                else:
                    self.results.append({
                        'category': CheckCategory.SEO,
                        'check_name': 'Missing Robots.txt',
                        'status': CheckStatus.WARNING,
                        'severity': Severity.LOW,
                        'page_url': self.base_url,
                        'details': f'No robots.txt found (HTTP {response.status})'
                    })
        except Exception as e:
            self.results.append({
                'category': CheckCategory.SEO,
                'check_name': 'Missing Robots.txt',
                'status': CheckStatus.WARNING,
                'severity': Severity.LOW,
                'page_url': self.base_url,
                'details': f'No robots.txt found (error: {str(e)[:50]})'
            })
    
    def check_copyright_year(self, html: str, url: str):
        """Check for outdated copyright year in footer"""
        import re
        from datetime import datetime
        
        soup = BeautifulSoup(html, 'html.parser')
        current_year = datetime.now().year
        
        footer = soup.find(['footer', 'div'], class_=lambda x: x and 'footer' in str(x).lower())
        search_areas = [footer] if footer else [soup]
        
        for area in search_areas:
            if not area:
                continue
            text = area.get_text() if area else ''
            
            copyright_patterns = [
                r'(?:©|copyright|\(c\))\s*(\d{4})',
                r'(\d{4})\s*(?:©|copyright)',
                r'(?:©|copyright)[^0-9]*(\d{4})',
            ]
            
            for pattern in copyright_patterns:
                matches = re.findall(pattern, text, re.IGNORECASE)
                for match in matches:
                    try:
                        year = int(match)
                        if 2000 <= year < current_year:
                            self.results.append({
                                'category': CheckCategory.CONTENT,
                                'check_name': 'Outdated Copyright Year',
                                'status': CheckStatus.FAIL,
                                'severity': Severity.MEDIUM,
                                'page_url': url,
                                'details': f'Copyright year shows {year} but current year is {current_year}. Update to "{current_year}" or "{year}-{current_year}"'
                            })
                            return
                        elif year == current_year:
                            self.results.append({
                                'category': CheckCategory.CONTENT,
                                'check_name': 'Copyright Year',
                                'status': CheckStatus.PASS,
                                'severity': Severity.LOW,
                                'page_url': url,
                                'details': f'Copyright year is current ({current_year})'
                            })
                            return
                    except ValueError:
                        continue
    
    async def check_dead_links(self, session: aiohttp.ClientSession, html: str, page_url: str):
        """Check all links on a page for 404/500 errors"""
        soup = BeautifulSoup(html, 'html.parser')
        links = soup.find_all('a', href=True)
        
        dead_links = []
        checked = set()
        
        for link in links[:50]:
            href = link.get('href', '')
            
            if not href or href.startswith('#') or href.startswith('javascript:') or href.startswith('mailto:') or href.startswith('tel:'):
                continue
            
            full_url = urljoin(page_url, href)
            
            if full_url in checked:
                continue
            checked.add(full_url)
            
            parsed = urlparse(full_url)
            is_internal = not parsed.netloc or parsed.netloc == self.domain
            
            try:
                try:
                    async with session.head(full_url, timeout=aiohttp.ClientTimeout(total=3), allow_redirects=True) as response:
                        status = response.status
                except:
                    async with session.get(full_url, timeout=aiohttp.ClientTimeout(total=5), allow_redirects=True) as response:
                        status = response.status
                
                if status == 404:
                    link_text = link.get_text(strip=True)[:30] or 'No text'
                    dead_links.append({
                        'href': href[:60],
                        'text': link_text,
                        'status': 404,
                        'is_internal': is_internal
                    })
                elif status >= 500:
                    link_text = link.get_text(strip=True)[:30] or 'No text'
                    dead_links.append({
                        'href': href[:60],
                        'text': link_text,
                        'status': status,
                        'is_internal': is_internal
                    })
            except Exception as e:
                if is_internal:
                    link_text = link.get_text(strip=True)[:30] or 'No text'
                    dead_links.append({
                        'href': href[:60],
                        'text': link_text,
                        'status': 'Error',
                        'is_internal': True,
                        'error': str(e)[:50]
                    })
        
        for dead in dead_links[:8]:
            link_type = 'Internal' if dead.get('is_internal') else 'External'
            self.results.append({
                'category': CheckCategory.DEVELOPMENT,
                'check_name': f'Dead Link ({dead["status"]})',
                'status': CheckStatus.FAIL,
                'severity': Severity.HIGH if dead.get('is_internal') else Severity.MEDIUM,
                'page_url': page_url,
                'details': f'{link_type} link "{dead["text"]}" is broken ({dead["status"]}): {dead["href"]}'
            })
    
    async def check_image_sizes(self, session: aiohttp.ClientSession, html: str, page_url: str):
        """Check image file sizes (>200KB is flagged)"""
        soup = BeautifulSoup(html, 'html.parser')
        images = soup.find_all('img', src=True)
        large_images = []
        
        for img in images[:10]:  # Limit to first 10 images per page
            img_src = img.get('src', '')
            if not img_src or img_src.startswith('data:'):
                continue
            
            try:
                if img_src.startswith('http'):
                    full_url = img_src
                elif img_src.startswith('//'):
                    full_url = 'https:' + img_src
                else:
                    full_url = urljoin(page_url, img_src)
                
                async with session.head(full_url, timeout=aiohttp.ClientTimeout(total=3)) as response:
                    if response.status == 200:
                        content_length = response.headers.get('Content-Length')
                        if content_length:
                            size_kb = int(content_length) / 1024
                            if size_kb > 200:
                                large_images.append(f'{img_src.split("/")[-1][:30]} ({size_kb:.0f}KB)')
            except:
                pass  # Skip on error
        
        if large_images:
            self.results.append({
                'category': CheckCategory.PERFORMANCE,
                'check_name': 'Large Images (>200KB)',
                'status': CheckStatus.WARNING,
                'severity': Severity.MEDIUM,
                'page_url': page_url,
                'details': f'{len(large_images)} images over 200KB: {", ".join(large_images[:3])}'
            })
    
    async def crawl(self):
        """Main crawl method"""
        async with aiohttp.ClientSession() as session:
            # Check for sitemap and robots.txt first
            await self.check_sitemap(session)
            await self.check_robots_txt(session)
            
            # Store homepage HTML for business context extraction
            homepage_html = None
            
            while self.to_visit and self.pages_crawled < self.max_pages:
                url = self.to_visit.pop(0)
                
                if url in self.visited_urls:
                    continue
                
                self.visited_urls.add(url)
                html, new_links = await self.fetch_page(session, url)
                
                if html:
                    # Save homepage HTML for context analysis
                    if url == self.base_url:
                        homepage_html = html
                        # Extract navigation structure from homepage
                        print("Extracting navigation structure from homepage...")
                        self.nav_service.extract_navigation(html)
                        # Check copyright year on homepage
                        self.check_copyright_year(html, url)
                    
                    # Extract meta info for display
                    soup_meta = BeautifulSoup(html, 'html.parser')
                    title_tag = soup_meta.find('title')
                    meta_desc_tag = soup_meta.find('meta', attrs={'name': 'description'})
                    
                    # Store page data for Phase 2 analysis
                    self.pages_data.append({
                        'url': url,
                        'html': html,
                        'meta_title': title_tag.string.strip() if title_tag and title_tag.string else '',
                        'meta_description': meta_desc_tag.get('content', '').strip() if meta_desc_tag else ''
                    })
                    
                    # Classify this page
                    self.page_metadata[url] = self.nav_service.classify_url(url)
                    
                    self.analyze_page(html, url)
                    
                    # Check image sizes on first 5 pages (efficient sampling)
                    if self.pages_crawled < 5:
                        await self.check_image_sizes(session, html, url)
                    
                    # Check for dead links on first 10 pages for comprehensive coverage
                    if self.pages_crawled < 10:
                        await self.check_dead_links(session, html, url)
                    
                    self.to_visit.extend(new_links)
                
                self.pages_crawled += 1
                if self.progress_callback:
                    unique_known = len(self.queued_urls)
                    raw_est = min(unique_known, self.max_pages)
                    self._estimated_total = max(self._estimated_total, raw_est)
                    self.progress_callback(self.pages_crawled, self._estimated_total, "crawling")
                
                await asyncio.sleep(0.1)
            
            if self.progress_callback:
                self.progress_callback(self.pages_crawled, self.pages_crawled, "analyzing")

            try:
                await asyncio.wait_for(self.analyze_alt_text_quality(homepage_html), timeout=15)
            except asyncio.TimeoutError:
                print("Alt text analysis timed out, skipping...")
            
            if self.progress_callback:
                self.progress_callback(self.pages_crawled, self.pages_crawled, "analyzing")

            try:
                await asyncio.wait_for(self.analyze_phase2_checks(), timeout=20)
            except asyncio.TimeoutError:
                print("Phase 2 checks timed out, skipping...")
            
            # Skip Phase 3 visual tests for speed (most expensive phase)
            # Visual tests can be added back as optional premium feature
            
            # After crawling, run Phase 4 form tests (with timeout)
            try:
                await asyncio.wait_for(self.analyze_phase4_checks(), timeout=15)
            except asyncio.TimeoutError:
                print("Phase 4 form tests timed out, skipping...")
            
            # After crawling, run Phase 5 enhanced checks (with timeout)
            try:
                await asyncio.wait_for(self.analyze_phase5_checks(homepage_html), timeout=20)
            except asyncio.TimeoutError:
                print("Phase 5 enhanced checks timed out, skipping...")
            
            # Add SEO metadata entries for all pages
            self._add_seo_metadata_entries()
    
    async def analyze_alt_text_quality(self, homepage_html: str):
        """Use AI to analyze alt text quality after crawling completes"""
        if not self.images_to_analyze:
            return
        
        try:
            # Initialize AI analyzer
            self.alt_analyzer = AltTextAnalyzer()
            
            # Extract business context from homepage
            if homepage_html:
                print(f"Extracting business context from homepage...")
                self.alt_analyzer.extract_business_context(homepage_html, self.base_url)
                print(f"Business context: {self.alt_analyzer.business_context}")
            
            # Analyze alt text quality for sample of images (limit to 15 to avoid timeout)
            sample_images = self.images_to_analyze[:15]
            print(f"Analyzing {len(sample_images)} sample images with alt text (out of {len(self.images_to_analyze)} total)...")
            poor_quality_issues = self.alt_analyzer.batch_analyze_images(sample_images)
            
            # Add poor quality alt text issues to results
            for issue in poor_quality_issues:
                severity_map = {
                    'critical': Severity.CRITICAL,
                    'high': Severity.HIGH,
                    'medium': Severity.MEDIUM,
                    'low': Severity.LOW
                }
                
                import re
                current_match = re.search(r'"([^"]+)"', issue['reason'])
                suggested_match = re.search(r'Suggested:\s*"([^"]+)"', issue['recommendation'])
                
                self.results.append({
                    'category': CheckCategory.SEO,
                    'check_name': 'Poor Quality Alt Text',
                    'status': CheckStatus.FAIL,
                    'severity': severity_map.get(issue['severity'], Severity.MEDIUM),
                    'page_url': issue['page_url'],
                    'details': f"Image: {issue['image_src']}",
                    'current_text': current_match.group(1) if current_match else '',
                    'suggested_text': suggested_match.group(1) if suggested_match else issue['recommendation'],
                    'image_src': issue['image_src']
                })
            
            print(f"Found {len(poor_quality_issues)} images with poor quality alt text")
        except Exception as e:
            print(f"Error during AI alt text analysis: {e}")
            # Continue without AI analysis if it fails
    
    async def analyze_phase2_checks(self):
        """Run Phase 2 automated checks after crawling completes"""
        if not self.pages_data:
            return
        
        try:
            # Limit to 20 pages for brand/tracking checks to avoid timeout
            sample_pages = self.pages_data[:10]
            print(f"Running Phase 2 automated checks on {len(sample_pages)} sample pages (out of {len(self.pages_data)} total)...")
            
            # Initialize services
            ai_utils = AIUtilsService()
            brand_service = BrandConsistencyService(ai_utils)
            tracking_service = TrackingValidationService()
            
            # Run batch analyses on sample
            brand_results = brand_service.batch_check_consistency(sample_pages)
            tracking_results = tracking_service.batch_check_tracking(sample_pages)
            
            # Add business name consistency issues
            for inconsistency in brand_results.get('inconsistencies', []):
                self.results.append({
                    'category': CheckCategory.CONTENT,
                    'check_name': 'Business Name Inconsistency',
                    'status': CheckStatus.FAIL,
                    'severity': Severity.MEDIUM,
                    'page_url': inconsistency['page_url'],
                    'details': f"Expected '{inconsistency['expected']}' but found '{inconsistency['found']}' ({inconsistency['issue_type']})"
                })
            
            # Add service area findings (informational)
            service_areas_found = brand_results.get('service_areas', [])
            if service_areas_found:
                locations = set()
                for sa in service_areas_found:
                    locations.update(sa.get('locations', []))
                
                self.results.append({
                    'category': CheckCategory.CONTENT,
                    'check_name': 'Service Area Detected',
                    'status': CheckStatus.PASS,
                    'severity': Severity.LOW,
                    'page_url': self.base_url,
                    'details': f"Service areas found: {', '.join(locations)}"
                })
            else:
                self.results.append({
                    'category': CheckCategory.CONTENT,
                    'check_name': 'Service Area Missing',
                    'status': CheckStatus.WARNING,
                    'severity': Severity.LOW,
                    'page_url': self.base_url,
                    'details': 'No clear service area/location information found on website'
                })
            
            # Add lead magnet validation results
            for lead_magnet in brand_results.get('lead_magnets', []):
                if lead_magnet['status'] == 'fail':
                    self.results.append({
                        'category': CheckCategory.CONTENT,
                        'check_name': 'Lead Magnet Not Redirecting to Blog',
                        'status': CheckStatus.FAIL,
                        'severity': Severity.MEDIUM,
                        'page_url': lead_magnet['page_url'],
                        'details': f"Lead magnet button '{lead_magnet['button_text']}' redirects to {lead_magnet['target_url']} instead of blog/resource page"
                    })
            
            # Add phone tracking issues
            for phone_issue in tracking_results.get('phone_tracking_issues', []):
                self.results.append({
                    'category': CheckCategory.SEO,
                    'check_name': 'Phone Click Tracking Missing',
                    'status': CheckStatus.WARNING,
                    'severity': Severity.MEDIUM,
                    'page_url': phone_issue['page_url'],
                    'details': f"{phone_issue['untracked_count']} phone number(s) without tracking: {', '.join(phone_issue['untracked_numbers'][:3])}"
                })
            
            # Add email tracking issues
            for email_issue in tracking_results.get('email_tracking_issues', []):
                self.results.append({
                    'category': CheckCategory.SEO,
                    'check_name': 'Email Click Tracking Missing',
                    'status': CheckStatus.WARNING,
                    'severity': Severity.MEDIUM,
                    'page_url': email_issue['page_url'],
                    'details': f"{email_issue['untracked_count']} email link(s) without tracking"
                })
            
            # Add form tracking issues
            for form_issue in tracking_results.get('form_tracking_issues', []):
                self.results.append({
                    'category': CheckCategory.SEO,
                    'check_name': 'Form Submit Tracking Missing',
                    'status': CheckStatus.WARNING,
                    'severity': Severity.MEDIUM,
                    'page_url': form_issue['page_url'],
                    'details': f"{form_issue['untracked_count']} form(s) without submit tracking"
                })
            
            print(f"Phase 2 checks complete: Found {len(brand_results.get('inconsistencies', []))} name inconsistencies, {len(tracking_results.get('phone_tracking_issues', []))} phone tracking issues, {len(tracking_results.get('form_tracking_issues', []))} form tracking issues")
            
        except Exception as e:
            print(f"Error during Phase 2 analysis: {e}")
            # Continue without Phase 2 analysis if it fails
    
    async def analyze_phase3_checks(self, homepage_html: str):
        """Run Phase 3 visual tests on sample pages after crawling completes"""
        if not self.pages_data:
            return
        
        try:
            from app.services.visual_testing_service import VisualTestingService
            
            print(f"Running Phase 3 visual tests on sample pages...")
            
            visual_service = VisualTestingService()
            
            sample_pages = self.pages_data[:2]
            
            phase3_timeout = 60
            
            for page_data in sample_pages:
                url = page_data['url']
                html = page_data['html']
                
                print(f"Visual testing: {url}")
                
                try:
                    visual_results = await asyncio.wait_for(
                        visual_service.run_visual_tests(
                            url, 
                            html,
                            homepage_html if url != self.base_url else None
                        ),
                        timeout=phase3_timeout
                    )
                except asyncio.TimeoutError:
                    print(f"Visual testing timed out for {url}, skipping...")
                    continue
                
                for layout_issue in visual_results.get('layout_issues', []):
                    self.results.append({
                        'category': CheckCategory.DESIGN,
                        'check_name': 'Responsive Layout Issue',
                        'status': CheckStatus.FAIL,
                        'severity': Severity.HIGH if layout_issue['severity'] == 'high' else Severity.MEDIUM,
                        'page_url': layout_issue['page_url'],
                        'details': f"{layout_issue['issue_type']} on {layout_issue['viewport']}: {layout_issue['details']}"
                    })
                
                for image_issue in visual_results.get('image_quality_issues', []):
                    severity_map = {
                        'high': Severity.HIGH,
                        'medium': Severity.MEDIUM,
                        'low': Severity.LOW
                    }
                    
                    self.results.append({
                        'category': CheckCategory.DESIGN,
                        'check_name': 'Low Quality Image',
                        'status': CheckStatus.FAIL,
                        'severity': severity_map.get(image_issue['severity'], Severity.MEDIUM),
                        'page_url': image_issue['page_url'],
                        'details': f"Image: {image_issue['image_url']} | Quality: {image_issue['quality_score']}/100 | Issues: {', '.join(image_issue['problems'])}"
                    })
                
                for flicker_issue in visual_results.get('flickering_issues', []):
                    self.results.append({
                        'category': CheckCategory.DEVELOPMENT,
                        'check_name': 'Page Flickering Detected',
                        'status': CheckStatus.FAIL,
                        'severity': Severity.HIGH if flicker_issue['severity'] == 'high' else Severity.MEDIUM,
                        'page_url': flicker_issue['page_url'],
                        'details': f"{flicker_issue['details']} (avg change: {flicker_issue['avg_change']}%)"
                    })
                
                for typo_issue in visual_results.get('typography_issues', []):
                    severity_map = {
                        'high': Severity.HIGH,
                        'medium': Severity.MEDIUM,
                        'low': Severity.LOW
                    }
                    
                    self.results.append({
                        'category': CheckCategory.DESIGN,
                        'check_name': 'Typography Inconsistency',
                        'status': CheckStatus.WARNING,
                        'severity': severity_map.get(typo_issue['severity'], Severity.LOW),
                        'page_url': typo_issue['page_url'],
                        'details': typo_issue['details']
                    })
            
            print(f"Phase 3 visual tests complete on {len(sample_pages)} pages")
            
        except Exception as e:
            print(f"Error during Phase 3 visual testing: {e}")
    
    async def analyze_phase4_checks(self):
        """Run Phase 4 form tests on sample pages after crawling completes"""
        if not self.pages_data:
            return
        
        try:
            from app.services.form_testing_service import FormTestingService
            
            print(f"Running Phase 4 form tests on sample pages...")
            
            form_service = FormTestingService()
            
            # Test forms on first 3 pages
            sample_pages = self.pages_data[:2]
            
            for page_data in sample_pages:
                url = page_data['url']
                html = page_data['html']
                
                print(f"Form testing: {url}")
                
                form_results = await form_service.run_form_tests(url, html)
                
                # Add validation issues
                for validation_issue in form_results.get('validation_issues', []):
                    severity_map = {
                        'high': Severity.HIGH,
                        'medium': Severity.MEDIUM,
                        'low': Severity.LOW
                    }
                    
                    self.results.append({
                        'category': CheckCategory.DEVELOPMENT,
                        'check_name': 'Form Validation Issue',
                        'status': CheckStatus.FAIL,
                        'severity': severity_map.get(validation_issue['severity'], Severity.MEDIUM),
                        'page_url': validation_issue['page_url'],
                        'details': f"{validation_issue['issue_type']}: {validation_issue['details']}"
                    })
                
                # Add submission results
                for submission in form_results.get('submission_results', []):
                    if submission.get('submitted') and submission.get('success_indicators'):
                        self.results.append({
                            'category': CheckCategory.CONTENT,
                            'check_name': 'Form Submission Success',
                            'status': CheckStatus.PASS,
                            'severity': Severity.LOW,
                            'page_url': submission['page_url'],
                            'details': f"Form submitted successfully with indicators: {', '.join(submission['success_indicators'])}"
                        })
                    elif submission.get('submitted'):
                        self.results.append({
                            'category': CheckCategory.DEVELOPMENT,
                            'check_name': 'Form Submission Unclear',
                            'status': CheckStatus.WARNING,
                            'severity': Severity.MEDIUM,
                            'page_url': submission['page_url'],
                            'details': 'Form submitted but no clear success indicators (no thank you message, redirect, or confirmation)'
                        })
                
                # Add email notification issues
                for email_issue in form_results.get('email_notification_issues', []):
                    severity_map = {
                        'high': Severity.HIGH,
                        'medium': Severity.MEDIUM,
                        'low': Severity.LOW
                    }
                    
                    self.results.append({
                        'category': CheckCategory.CONTENT,
                        'check_name': 'Email Notification Missing',
                        'status': CheckStatus.WARNING,
                        'severity': severity_map.get(email_issue['severity'], Severity.LOW),
                        'page_url': email_issue['page_url'],
                        'details': email_issue['details']
                    })
            
            print(f"Phase 4 form tests complete on {len(sample_pages)} pages")
            
        except Exception as e:
            print(f"Error during Phase 4 form testing: {e}")
    
    async def analyze_phase5_checks(self, homepage_html: str):
        """Run Phase 5 enhanced checks on all pages after crawling completes"""
        if not self.pages_data:
            return
        
        try:
            from app.services.enhanced_content_service import EnhancedContentService
            from app.services.enhanced_visual_service import EnhancedVisualService
            from app.services.design_branding_service import DesignBrandingService
            from app.services.advanced_features_service import AdvancedFeaturesService
            from app.services.playwright_service import PlaywrightService
            from app.services.visual_regression import VisualRegressionService
            
            print(f"Running Phase 5 enhanced checks...")
            
            ai_utils = AIUtilsService()
            content_service = EnhancedContentService(ai_utils)
            visual_regression = VisualRegressionService()
            visual_service = EnhancedVisualService(visual_regression)
            design_service = DesignBrandingService()
            advanced_service = AdvancedFeaturesService()
            
            playwright_service = None
            
            for i, page_data in enumerate(self.pages_data[:2]):
                url = page_data['url']
                html = page_data['html']
                is_homepage = (url == self.base_url)
                
                print(f"Phase 5 checks on page {i+1}/3: {url}")
                
                content_issues = await content_service.run_all_content_checks(html, url)
                for issue in content_issues:
                    status = CheckStatus.PASS if issue.get('status') == 'pass' else (CheckStatus.WARNING if issue['severity'] == 'info' else CheckStatus.FAIL)
                    severity_map = {'high': Severity.HIGH, 'medium': Severity.MEDIUM, 'low': Severity.LOW, 'info': Severity.LOW}
                    
                    result_entry = {
                        'category': CheckCategory.CONTENT if 'cta' in issue.get('issue_type', '') or 'spelling' in issue.get('issue_type', '') else CheckCategory.SEO,
                        'check_name': issue['issue_type'].replace('_', ' ').title(),
                        'status': status,
                        'severity': severity_map.get(issue['severity'], Severity.MEDIUM),
                        'page_url': url,
                        'details': issue['details']
                    }
                    
                    if issue.get('issue_type') == 'spelling_errors' and issue.get('errors'):
                        for error in issue['errors'][:3]:
                            error_result = result_entry.copy()
                            error_result['misspelled_word'] = error.get('word', '')
                            error_result['correct_word'] = error.get('correction', '')
                            error_result['details'] = f"Spelling error in: \"{error.get('context', '')}\"" if error.get('context') else issue['details']
                            self.results.append(error_result)
                    else:
                        self.results.append(result_entry)
                
                design_issues = await design_service.run_all_design_checks(html, url, is_homepage, playwright_service)
                for issue in design_issues:
                    status = CheckStatus.PASS if issue.get('status') == 'pass' else CheckStatus.FAIL
                    severity_map = {'high': Severity.HIGH, 'medium': Severity.MEDIUM, 'low': Severity.LOW, 'info': Severity.LOW}
                    
                    self.results.append({
                        'category': CheckCategory.DESIGN,
                        'check_name': issue['issue_type'].replace('_', ' ').title(),
                        'status': status,
                        'severity': severity_map.get(issue['severity'], Severity.MEDIUM),
                        'page_url': url,
                        'details': issue['details']
                    })
                
                advanced_issues = await advanced_service.run_all_advanced_checks(html, url, is_homepage, self.base_url)
                for issue in advanced_issues:
                    status = CheckStatus.PASS if issue.get('status') == 'pass' else (CheckStatus.WARNING if issue['severity'] == 'low' else CheckStatus.FAIL)
                    severity_map = {'high': Severity.HIGH, 'medium': Severity.MEDIUM, 'low': Severity.LOW, 'info': Severity.LOW}
                    
                    self.results.append({
                        'category': CheckCategory.CONTENT,
                        'check_name': issue['issue_type'].replace('_', ' ').title(),
                        'status': status,
                        'severity': severity_map.get(issue['severity'], Severity.MEDIUM),
                        'page_url': url,
                        'details': issue['details']
                    })
            
            duplicate_issues = design_service.detect_duplicate_images()
            for issue in duplicate_issues:
                self.results.append({
                    'category': CheckCategory.DESIGN,
                    'check_name': 'Duplicate Image',
                    'status': CheckStatus.WARNING,
                    'severity': Severity.LOW,
                    'page_url': issue['page_url'],
                    'details': issue['details'],
                    'image_src': issue.get('image_src', '')
                })
            
            print(f"Phase 5 enhanced checks complete")
            
        except Exception as e:
            print(f"Error during Phase 5 checks: {e}")
            import traceback
            traceback.print_exc()
    
    def _add_seo_metadata_entries(self):
        """Add SEO metadata info entries for all crawled pages"""
        for page in self.pages_data:
            meta_title = page.get('meta_title', '')
            meta_desc = page.get('meta_description', '')
            
            self.results.append({
                'category': CheckCategory.SEO,
                'check_name': 'Page SEO Metadata',
                'status': CheckStatus.INFO,
                'severity': Severity.INFO,
                'page_url': page['url'],
                'details': f"Title: {meta_title[:100]}..." if len(meta_title) > 100 else f"Title: {meta_title}" if meta_title else "Title: (missing)",
                'meta_title': meta_title,
                'meta_description': meta_desc
            })
    
    def get_results(self) -> List[Dict]:
        """Get all audit results"""
        return self.results
    
    def get_grouped_results(self) -> Dict:
        """Get results grouped by navigation structure"""
        return self.nav_service.group_results_by_navigation(self.results, self.page_metadata)
    
    def get_page_metadata(self) -> Dict[str, Dict]:
        """Get page classification metadata"""
        return self.page_metadata
    
    def get_nav_structure(self) -> Dict:
        """Get detected navigation structure"""
        return self.nav_service.nav_structure
    
    def get_seo_metadata(self) -> List[Dict]:
        """Get SEO metadata (title, description) for all crawled pages"""
        return [
            {
                'url': page['url'],
                'meta_title': page.get('meta_title', ''),
                'meta_description': page.get('meta_description', '')
            }
            for page in self.pages_data
        ]
    
    def get_category_score(self, category: str) -> float:
        """Calculate score for a specific category"""
        category_results = [r for r in self.results if r['category'].value == category]
        
        if not category_results:
            return 100.0
        
        passed = len([r for r in category_results if r['status'] == CheckStatus.PASS])
        total = len(category_results)
        
        return (passed / total) * 100 if total > 0 else 100.0
