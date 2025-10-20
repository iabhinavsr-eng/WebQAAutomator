import aiohttp
import asyncio
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from typing import Set, List, Dict
from ..models.site import CheckCategory, CheckStatus, Severity
from .alt_text_analyzer import AltTextAnalyzer

class CrawlerService:
    def __init__(self, base_url: str, max_pages: int = 400):
        self.base_url = base_url.rstrip('/')
        self.max_pages = max_pages
        self.visited_urls: Set[str] = set()
        self.to_visit: List[str] = [self.base_url]
        self.results: List[Dict] = []
        self.pages_crawled = 0
        self.alt_analyzer = None
        self.images_to_analyze: List[Dict] = []
        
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
    
    def extract_links(self, html: str, base_url: str) -> List[str]:
        """Extract all links from HTML"""
        soup = BeautifulSoup(html, 'html.parser')
        links = []
        
        for link in soup.find_all('a', href=True):
            href = link['href']
            full_url = urljoin(base_url, href)
            
            parsed = urlparse(full_url)
            if parsed.netloc == self.domain and parsed.scheme in ['http', 'https']:
                clean_url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
                if clean_url not in self.visited_urls:
                    links.append(clean_url)
        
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
        for img in images:
            img_src = img.get('src', '')
            
            # Skip tracking pixels and external social media images
            skip_domains = ['facebook.com', 'fbcdn.net', 'twitter.com', 'linkedin.com', 
                          'google-analytics.com', 'doubleclick.net', 'googletagmanager.com']
            if any(domain in img_src for domain in skip_domains):
                continue
            
            # Get full image URL
            if img_src:
                if img_src.startswith('http'):
                    full_img_src = img_src
                else:
                    full_img_src = urljoin(url, img_src)
            else:
                full_img_src = 'Image with no src attribute'
            
            # Check if alt attribute exists and has content
            alt_text = img.get('alt')
            if alt_text is None or alt_text.strip() == '':
                self.results.append({
                    'category': CheckCategory.ACCESSIBILITY,
                    'check_name': 'Missing Alt Text',
                    'status': CheckStatus.FAIL,
                    'severity': Severity.MEDIUM,
                    'page_url': url,
                    'details': f'Image missing alt text: {full_img_src}'
                })
            else:
                # Collect images with alt text for AI analysis later
                self.images_to_analyze.append({
                    'alt_text': alt_text,
                    'src': full_img_src,
                    'page_url': url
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
        
        # Content Testing: Generic link text validation
        links = soup.find_all('a')
        generic_texts = ['click here', 'read more', 'learn more', 'click', 'here']
        for link in links:
            link_text = link.get_text().strip().lower()
            if link_text in generic_texts:
                self.results.append({
                    'category': CheckCategory.SEO,
                    'check_name': 'Generic Link Text',
                    'status': CheckStatus.WARNING,
                    'severity': Severity.LOW,
                    'page_url': url,
                    'details': f'Generic link text found: "{link_text}" - not SEO-friendly'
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
        
        # SEO: Check for schema markup
        schema_tags = soup.find_all('script', type='application/ld+json')
        if not schema_tags and url == self.base_url:
            self.results.append({
                'category': CheckCategory.SEO,
                'check_name': 'Missing Schema Markup',
                'status': CheckStatus.WARNING,
                'severity': Severity.LOW,
                'page_url': url,
                'details': 'No structured data (schema.org) found'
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
                if response.status != 200:
                    self.results.append({
                        'category': CheckCategory.SEO,
                        'check_name': 'Missing Robots.txt',
                        'status': CheckStatus.WARNING,
                        'severity': Severity.LOW,
                        'page_url': self.base_url,
                        'details': 'No robots.txt found'
                    })
        except:
            self.results.append({
                'category': CheckCategory.SEO,
                'check_name': 'Missing Robots.txt',
                'status': CheckStatus.WARNING,
                'severity': Severity.LOW,
                'page_url': self.base_url,
                'details': 'No robots.txt found'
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
                    
                    self.analyze_page(html, url)
                    self.to_visit.extend([link for link in new_links if link not in self.visited_urls])
                
                self.pages_crawled += 1
                
                await asyncio.sleep(0.1)
            
            # After crawling, run AI analysis on alt text quality
            await self.analyze_alt_text_quality(homepage_html)
    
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
            
            # Analyze alt text quality for all collected images
            print(f"Analyzing {len(self.images_to_analyze)} images with alt text...")
            poor_quality_issues = self.alt_analyzer.batch_analyze_images(self.images_to_analyze)
            
            # Add poor quality alt text issues to results
            for issue in poor_quality_issues:
                severity_map = {
                    'critical': Severity.CRITICAL,
                    'high': Severity.HIGH,
                    'medium': Severity.MEDIUM,
                    'low': Severity.LOW
                }
                
                self.results.append({
                    'category': CheckCategory.SEO,
                    'check_name': 'Poor Quality Alt Text',
                    'status': CheckStatus.FAIL,
                    'severity': severity_map.get(issue['severity'], Severity.MEDIUM),
                    'page_url': issue['page_url'],
                    'details': f"Image: {issue['image_src']} | {issue['reason']} | Recommendation: {issue['recommendation']}"
                })
            
            print(f"Found {len(poor_quality_issues)} images with poor quality alt text")
        except Exception as e:
            print(f"Error during AI alt text analysis: {e}")
            # Continue without AI analysis if it fails
    
    def get_results(self) -> List[Dict]:
        """Get all audit results"""
        return self.results
    
    def get_category_score(self, category: str) -> float:
        """Calculate score for a specific category"""
        category_results = [r for r in self.results if r['category'].value == category]
        
        if not category_results:
            return 100.0
        
        passed = len([r for r in category_results if r['status'] == CheckStatus.PASS])
        total = len(category_results)
        
        return (passed / total) * 100 if total > 0 else 100.0
