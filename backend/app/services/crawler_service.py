import aiohttp
import asyncio
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from typing import Set, List, Dict
from ..models.site import CheckCategory, CheckStatus, Severity

class CrawlerService:
    def __init__(self, base_url: str, max_pages: int = 400):
        self.base_url = base_url.rstrip('/')
        self.max_pages = max_pages
        self.visited_urls: Set[str] = set()
        self.to_visit: List[str] = [self.base_url]
        self.results: List[Dict] = []
        self.pages_crawled = 0
        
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
            
            # Check if alt attribute exists and has content
            alt_text = img.get('alt')
            if alt_text is None or alt_text.strip() == '':
                # Get a more descriptive path
                if img_src:
                    if img_src.startswith('http'):
                        img_description = img_src
                    else:
                        img_description = urljoin(url, img_src)
                else:
                    img_description = 'Image with no src attribute'
                
                self.results.append({
                    'category': CheckCategory.ACCESSIBILITY,
                    'check_name': 'Missing Alt Text',
                    'status': CheckStatus.FAIL,
                    'severity': Severity.MEDIUM,
                    'page_url': url,
                    'details': f'Image missing alt text: {img_description}'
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
        if canonical:
            self.results.append({
                'category': CheckCategory.SEO,
                'check_name': 'Canonical Tag',
                'status': CheckStatus.PASS,
                'severity': Severity.LOW,
                'page_url': url,
                'details': 'Canonical tag present'
            })
    
    async def crawl(self):
        """Main crawl method"""
        async with aiohttp.ClientSession() as session:
            while self.to_visit and self.pages_crawled < self.max_pages:
                url = self.to_visit.pop(0)
                
                if url in self.visited_urls:
                    continue
                
                self.visited_urls.add(url)
                html, new_links = await self.fetch_page(session, url)
                
                if html:
                    self.analyze_page(html, url)
                    self.to_visit.extend([link for link in new_links if link not in self.visited_urls])
                
                self.pages_crawled += 1
                
                await asyncio.sleep(0.1)
    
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
