from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from typing import Dict, List, Set, Optional
import re

class NavigationService:
    """Service to extract and classify pages based on navigation structure"""
    
    NAV_TYPE_MAIN = 'main_nav'
    NAV_TYPE_SERVICE = 'service_subpage'
    NAV_TYPE_SERVICE_AREA = 'service_area'
    NAV_TYPE_OTHER = 'other'
    
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip('/')
        parsed = urlparse(self.base_url)
        self.domain = parsed.netloc
        self.nav_structure = {}
        self.page_metadata = {}
        
    def extract_navigation(self, homepage_html: str) -> Dict:
        """Extract navigation structure from homepage HTML"""
        soup = BeautifulSoup(homepage_html, 'html.parser')
        
        nav_elements = soup.find_all(['nav', 'header'])
        if not nav_elements:
            nav_elements = [soup]
        
        main_nav_links = []
        dropdown_menus = {}
        
        for nav in nav_elements:
            nav_links = nav.find_all('a', href=True)
            
            for link in nav_links:
                href = link.get('href', '')
                text = link.get_text(strip=True)
                
                if not text or len(text) > 50:
                    continue
                if href.startswith('#') or href.startswith('tel:') or href.startswith('mailto:'):
                    continue
                
                full_url = self._normalize_url(href)
                if not full_url or not self._is_internal_url(full_url):
                    continue
                
                parent = link.find_parent(['li', 'div'])
                if parent:
                    dropdown = parent.find(['ul', 'div'], class_=lambda x: x and any(
                        kw in str(x).lower() for kw in ['dropdown', 'submenu', 'sub-menu', 'menu-item']
                    ))
                    
                    if dropdown:
                        dropdown_links = dropdown.find_all('a', href=True)
                        children = []
                        for child_link in dropdown_links:
                            child_href = child_link.get('href', '')
                            child_text = child_link.get_text(strip=True)
                            child_url = self._normalize_url(child_href)
                            if child_url and child_text and self._is_internal_url(child_url):
                                children.append({
                                    'url': child_url,
                                    'text': child_text
                                })
                        if children:
                            dropdown_menus[full_url] = {
                                'text': text,
                                'url': full_url,
                                'children': children
                            }
                
                if full_url not in [link['url'] for link in main_nav_links]:
                    main_nav_links.append({
                        'url': full_url,
                        'text': text
                    })
        
        unique_links = []
        seen_urls = set()
        for link in main_nav_links:
            if link['url'] not in seen_urls:
                seen_urls.add(link['url'])
                unique_links.append(link)
        
        self.nav_structure = {
            'main_nav': unique_links[:20],
            'dropdowns': dropdown_menus
        }
        
        return self.nav_structure
    
    def classify_url(self, url: str) -> Dict:
        """Classify a URL based on navigation structure and URL patterns"""
        normalized = self._normalize_url(url)
        if not normalized:
            return {'nav_type': self.NAV_TYPE_OTHER, 'parent': None, 'display_name': url}
        
        main_nav_urls = {link['url']: link['text'] for link in self.nav_structure.get('main_nav', [])}
        if normalized in main_nav_urls:
            return {
                'nav_type': self.NAV_TYPE_MAIN,
                'parent': None,
                'display_name': main_nav_urls[normalized],
                'order': list(main_nav_urls.keys()).index(normalized)
            }
        
        for parent_url, dropdown in self.nav_structure.get('dropdowns', {}).items():
            for child in dropdown.get('children', []):
                if child['url'] == normalized:
                    parent_text = dropdown['text'].lower()
                    if 'service' in parent_text and 'area' in parent_text:
                        nav_type = self.NAV_TYPE_SERVICE_AREA
                    elif 'service' in parent_text:
                        nav_type = self.NAV_TYPE_SERVICE
                    else:
                        nav_type = self.NAV_TYPE_SERVICE
                    
                    return {
                        'nav_type': nav_type,
                        'parent': parent_url,
                        'parent_name': dropdown['text'],
                        'display_name': child['text']
                    }
        
        return self._classify_by_url_pattern(normalized)
    
    def _classify_by_url_pattern(self, url: str) -> Dict:
        """Fallback classification based on URL patterns"""
        parsed = urlparse(url)
        path = parsed.path.lower()
        
        service_area_patterns = [
            '/service-area', '/service_area', '/location', '/areas',
            '/serving', '/cities', '/towns', '/neighborhoods'
        ]
        for pattern in service_area_patterns:
            if pattern in path:
                return {
                    'nav_type': self.NAV_TYPE_SERVICE_AREA,
                    'parent': None,
                    'display_name': self._url_to_display_name(url)
                }
        
        service_patterns = ['/services/', '/service/', '/pages/']
        for pattern in service_patterns:
            if pattern in path:
                return {
                    'nav_type': self.NAV_TYPE_SERVICE,
                    'parent': None,
                    'display_name': self._url_to_display_name(url)
                }
        
        blog_patterns = ['/blog', '/news', '/articles', '/posts']
        for pattern in blog_patterns:
            if pattern in path:
                return {
                    'nav_type': self.NAV_TYPE_OTHER,
                    'parent': 'blog',
                    'display_name': self._url_to_display_name(url)
                }
        
        return {
            'nav_type': self.NAV_TYPE_OTHER,
            'parent': None,
            'display_name': self._url_to_display_name(url)
        }
    
    def _normalize_url(self, url: str) -> Optional[str]:
        """Normalize URL to absolute form"""
        if not url:
            return None
        
        if url.startswith('//'):
            url = 'https:' + url
        elif url.startswith('/'):
            url = urljoin(self.base_url, url)
        elif not url.startswith('http'):
            url = urljoin(self.base_url, url)
        
        return url.rstrip('/').split('#')[0].split('?')[0]
    
    def _is_internal_url(self, url: str) -> bool:
        """Check if URL is internal to the domain"""
        try:
            parsed = urlparse(url)
            return parsed.netloc == self.domain or parsed.netloc == ''
        except:
            return False
    
    def _url_to_display_name(self, url: str) -> str:
        """Convert URL to display name"""
        parsed = urlparse(url)
        path = parsed.path.strip('/')
        if not path:
            return 'Home'
        
        last_segment = path.split('/')[-1]
        name = last_segment.replace('-', ' ').replace('_', ' ')
        return name.title()
    
    def classify_all_pages(self, urls: List[str]) -> Dict[str, Dict]:
        """Classify all pages and return metadata dict"""
        for url in urls:
            self.page_metadata[url] = self.classify_url(url)
        return self.page_metadata
    
    def _normalize_page_url(self, url: str) -> str:
        """Normalize a page URL for consistent grouping"""
        if not url:
            return url
        normalized = url.rstrip('/').split('#')[0].split('?')[0]
        return normalized

    def _is_homepage(self, url: str) -> bool:
        """Check if a URL is the homepage"""
        normalized = self._normalize_page_url(url)
        base_normalized = self._normalize_page_url(self.base_url)
        return normalized == base_normalized

    def group_results_by_navigation(self, results: List[Dict], page_metadata: Dict[str, Dict]) -> Dict:
        """Group scan results by navigation structure"""
        grouped = {
            'main_nav': [],
            'services': [],
            'service_areas': [],
            'other': [],
            'summary': {
                'main_nav_count': 0,
                'services_count': 0,
                'service_areas_count': 0,
                'other_count': 0
            }
        }
        
        pages_with_issues = {}
        for result in results:
            page_url = result.get('page_url', '')
            normalized = self._normalize_page_url(page_url)
            if normalized not in pages_with_issues:
                pages_with_issues[normalized] = []
            pages_with_issues[normalized].append(result)
        
        normalized_metadata = {}
        for url, meta in page_metadata.items():
            normalized_metadata[self._normalize_page_url(url)] = meta

        for page_url, issues in pages_with_issues.items():
            if self._is_homepage(page_url):
                nav_type = self.NAV_TYPE_MAIN
                metadata = {'nav_type': self.NAV_TYPE_MAIN, 'display_name': 'Home', 'parent': None}
            else:
                metadata = normalized_metadata.get(page_url, self._classify_by_url_pattern(page_url))
                nav_type = metadata.get('nav_type', self.NAV_TYPE_OTHER)
            
            page_entry = {
                'url': page_url,
                'display_name': metadata.get('display_name', page_url),
                'parent': metadata.get('parent'),
                'parent_name': metadata.get('parent_name'),
                'issues': issues,
                'issue_count': len(issues)
            }
            
            if nav_type == self.NAV_TYPE_MAIN:
                grouped['main_nav'].append(page_entry)
                grouped['summary']['main_nav_count'] += 1
            elif nav_type == self.NAV_TYPE_SERVICE:
                grouped['services'].append(page_entry)
                grouped['summary']['services_count'] += 1
            elif nav_type == self.NAV_TYPE_SERVICE_AREA:
                grouped['service_areas'].append(page_entry)
                grouped['summary']['service_areas_count'] += 1
            else:
                grouped['other'].append(page_entry)
                grouped['summary']['other_count'] += 1
        
        for key in ['main_nav', 'services', 'service_areas']:
            grouped[key].sort(key=lambda x: x.get('display_name', ''))
        
        return grouped
