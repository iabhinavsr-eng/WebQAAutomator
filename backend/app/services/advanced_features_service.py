import re
from typing import Dict, List
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import logging

logger = logging.getLogger(__name__)

class AdvancedFeaturesService:
    """
    Advanced QA features covering:
    - Lead magnet validation (button redirects to blog post)
    - Reviews page testing
    - Social media link validation
    - Business GBL (Google Business Listing) validation
    - Contact information validation
    - Sitemap.xml checking
    """
    
    def __init__(self):
        self.sitemap_url = None
        self.social_links = {}
        
    def validate_lead_magnet(self, html: str, url: str) -> List[Dict]:
        """
        Check if lead magnet buttons redirect to blog posts with forms
        """
        issues = []
        soup = BeautifulSoup(html, 'html.parser')
        
        lead_magnet_keywords = ['download', 'free guide', 'ebook', 'whitepaper', 'lead magnet', 'free resource']
        
        buttons = soup.find_all(['a', 'button'])
        
        for button in buttons:
            text = button.get_text(strip=True).lower()
            
            if any(keyword in text for keyword in lead_magnet_keywords):
                href = button.get('href', '') if button.name == 'a' else ''
                
                if href:
                    is_blog = any(keyword in href.lower() for keyword in ['blog', 'article', 'post', 'resource', 'guide'])
                    
                    if not is_blog:
                        issues.append({
                            'page_url': url,
                            'issue_type': 'lead_magnet_not_blog',
                            'button_text': button.get_text(strip=True),
                            'target_url': href,
                            'details': f'Lead magnet button "{button.get_text(strip=True)}" does not redirect to blog post',
                            'severity': 'medium',
                            'recommendation': 'Lead magnets should redirect to blog posts with forms embedded'
                        })
                    
                    if 'download' in text.lower():
                        issues.append({
                            'page_url': url,
                            'issue_type': 'download_word_used',
                            'button_text': button.get_text(strip=True),
                            'details': f'Button uses "Download" - should be replaced with "Read" per checklist',
                            'severity': 'low',
                            'recommendation': 'Replace "Download" with "Read" for lead magnet buttons'
                        })
        
        return issues
    
    def detect_review_form(self, html: str, url: str) -> List[Dict]:
        """
        Detect and validate review forms on review pages
        """
        issues = []
        
        if 'review' not in url.lower():
            return issues
        
        soup = BeautifulSoup(html, 'html.parser')
        
        forms = soup.find_all('form')
        review_form_found = False
        
        for form in forms:
            form_text = form.get_text(strip=True).lower()
            if any(keyword in form_text for keyword in ['review', 'rating', 'feedback', 'testimonial']):
                review_form_found = True
                break
        
        if not review_form_found:
            issues.append({
                'page_url': url,
                'issue_type': 'missing_review_form',
                'details': 'Review page detected but no review submission form found',
                'severity': 'high',
                'recommendation': 'Add a review submission form to allow customers to leave reviews'
            })
        else:
            issues.append({
                'page_url': url,
                'issue_type': 'review_form_detected',
                'details': 'Review form found on reviews page',
                'severity': 'info',
                'status': 'pass'
            })
        
        return issues
    
    def validate_social_media_links(self, html: str, url: str) -> List[Dict]:
        """
        Validate social media links are present and valid
        """
        issues = []
        soup = BeautifulSoup(html, 'html.parser')
        
        social_platforms = {
            'facebook': r'facebook\.com',
            'twitter': r'twitter\.com|x\.com',
            'instagram': r'instagram\.com',
            'linkedin': r'linkedin\.com',
            'youtube': r'youtube\.com',
            'tiktok': r'tiktok\.com',
            'pinterest': r'pinterest\.com'
        }
        
        links = soup.find_all('a', href=True)
        found_platforms = []
        
        for link in links:
            href = link.get('href', '').lower()
            for platform, pattern in social_platforms.items():
                if re.search(pattern, href):
                    found_platforms.append(platform)
                    self.social_links[platform] = href
        
        if found_platforms:
            issues.append({
                'page_url': url,
                'issue_type': 'social_media_links_detected',
                'platforms': list(set(found_platforms)),
                'details': f'Found social media links: {", ".join(set(found_platforms))}',
                'severity': 'info',
                'status': 'pass'
            })
        else:
            issues.append({
                'page_url': url,
                'issue_type': 'no_social_media_links',
                'details': 'No social media links detected on page',
                'severity': 'low',
                'recommendation': 'Add social media links to footer or header'
            })
        
        return issues
    
    def validate_google_business_listing(self, html: str, url: str) -> List[Dict]:
        """
        Detect Google Business Listing (GBL) link
        """
        issues = []
        soup = BeautifulSoup(html, 'html.parser')
        
        links = soup.find_all('a', href=True)
        gbl_found = False
        
        for link in links:
            href = link.get('href', '').lower()
            if 'google.com/maps' in href or 'goo.gl/maps' in href or 'g.page' in href:
                gbl_found = True
                break
        
        if gbl_found:
            issues.append({
                'page_url': url,
                'issue_type': 'gbl_link_detected',
                'details': 'Google Business Listing link found',
                'severity': 'info',
                'status': 'pass'
            })
        else:
            issues.append({
                'page_url': url,
                'issue_type': 'no_gbl_link',
                'details': 'No Google Business Listing link detected',
                'severity': 'low',
                'recommendation': 'Add Google Business Listing link to footer for local SEO'
            })
        
        return issues
    
    def validate_contact_information(self, html: str, url: str) -> List[Dict]:
        """
        Validate presence of email address, phone number, and physical address
        """
        issues = []
        soup = BeautifulSoup(html, 'html.parser')
        
        for script in soup(["script", "style", "noscript"]):
            script.decompose()
        
        text_content = soup.get_text(separator=' ', strip=True)
        
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        phone_pattern = r'\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'
        
        emails_found = re.findall(email_pattern, text_content)
        phones_found = re.findall(phone_pattern, text_content)
        
        address_keywords = ['address', 'location', 'suite', 'building', 'street', 'avenue', 'road']
        has_address = any(keyword in text_content.lower() for keyword in address_keywords)
        
        if not emails_found:
            issues.append({
                'page_url': url,
                'issue_type': 'missing_email',
                'details': 'No email address detected on page',
                'severity': 'medium',
                'recommendation': 'Add business email address for customer contact'
            })
        
        if not phones_found:
            issues.append({
                'page_url': url,
                'issue_type': 'missing_phone',
                'details': 'No phone number detected on page',
                'severity': 'medium',
                'recommendation': 'Add business phone number for customer contact'
            })
        
        if not has_address:
            issues.append({
                'page_url': url,
                'issue_type': 'missing_address',
                'details': 'No physical address detected on page',
                'severity': 'low',
                'recommendation': 'Add business address for local credibility'
            })
        
        return issues
    
    async def validate_sitemap(self, base_url: str) -> List[Dict]:
        """
        Check for sitemap.xml and validate structure
        """
        issues = []
        
        try:
            import aiohttp
            
            sitemap_url = urljoin(base_url, '/sitemap.xml')
            
            async with aiohttp.ClientSession() as session:
                async with session.get(sitemap_url, timeout=aiohttp.ClientTimeout(total=10)) as response:
                    if response.status == 200:
                        content = await response.text()
                        
                        if '<urlset' in content or '<sitemapindex' in content:
                            url_count = content.count('<loc>')
                            
                            issues.append({
                                'page_url': base_url,
                                'issue_type': 'sitemap_found',
                                'sitemap_url': sitemap_url,
                                'url_count': url_count,
                                'details': f'Sitemap found with {url_count} URLs',
                                'severity': 'info',
                                'status': 'pass'
                            })
                        else:
                            issues.append({
                                'page_url': base_url,
                                'issue_type': 'invalid_sitemap',
                                'details': 'Sitemap.xml exists but format is invalid',
                                'severity': 'medium'
                            })
                    else:
                        issues.append({
                            'page_url': base_url,
                            'issue_type': 'missing_sitemap',
                            'details': 'Sitemap.xml not found (404)',
                            'severity': 'medium',
                            'recommendation': 'Create sitemap.xml for better SEO indexing'
                        })
                        
        except Exception as e:
            logger.error(f"Sitemap validation failed: {e}")
            issues.append({
                'page_url': base_url,
                'issue_type': 'sitemap_check_failed',
                'details': f'Could not check sitemap: {str(e)}',
                'severity': 'low'
            })
        
        return issues
    
    async def run_all_advanced_checks(self, html: str, url: str, is_homepage: bool, base_url: str) -> List[Dict]:
        """
        Run all advanced feature checks
        """
        all_issues = []
        
        all_issues.extend(self.validate_lead_magnet(html, url))
        all_issues.extend(self.detect_review_form(html, url))
        
        if is_homepage:
            all_issues.extend(self.validate_social_media_links(html, url))
            all_issues.extend(self.validate_google_business_listing(html, url))
            all_issues.extend(self.validate_contact_information(html, url))
            
            sitemap_issues = await self.validate_sitemap(base_url)
            all_issues.extend(sitemap_issues)
        
        return all_issues
