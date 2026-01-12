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
        Reduced false positives: only report issues when clear lead magnet pattern found
        """
        issues = []
        soup = BeautifulSoup(html, 'html.parser')
        
        lead_magnet_keywords = ['free guide', 'ebook', 'whitepaper', 'lead magnet', 'free resource', 'free ebook', 'free download']
        download_only_keywords = ['download now', 'download free', 'download ebook']
        
        blog_url_patterns = ['blog', 'article', 'post', 'resource', 'guide', 'news', 'library', 'learn']
        
        buttons = soup.find_all(['a', 'button'])
        found_lead_magnets = []
        
        for button in buttons:
            text = button.get_text(strip=True).lower()
            href = button.get('href', '') if button.name == 'a' else ''
            
            is_strong_match = any(keyword in text for keyword in lead_magnet_keywords)
            is_download_match = any(keyword in text for keyword in download_only_keywords)
            
            if not is_strong_match and not is_download_match:
                continue
            
            if not href or href.startswith('#') or href.startswith('javascript:'):
                continue
            
            found_lead_magnets.append({
                'text': button.get_text(strip=True),
                'href': href,
                'is_strong': is_strong_match
            })
            
            is_blog = any(pattern in href.lower() for pattern in blog_url_patterns)
            
            if is_strong_match and href and not is_blog:
                issues.append({
                    'page_url': url,
                    'issue_type': 'lead_magnet_not_blog',
                    'button_text': button.get_text(strip=True),
                    'target_url': href[:80],
                    'details': f'Lead magnet "{button.get_text(strip=True)[:40]}" may not redirect to content page',
                    'severity': 'low',
                    'recommendation': 'Lead magnets typically redirect to blog posts with forms embedded'
                })
            
            if is_strong_match and 'download' in text and not is_blog:
                issues.append({
                    'page_url': url,
                    'issue_type': 'download_word_used',
                    'button_text': button.get_text(strip=True),
                    'details': f'Button uses "Download" - consider replacing with "Read" or "Get"',
                    'severity': 'low',
                    'recommendation': 'Replace "Download" with "Read" for better UX'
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
        Validate social media links are present, valid, and go to correct platforms
        Detects: wrong redirects (e.g., Twitter icon → YouTube), login page redirects
        """
        issues = []
        soup = BeautifulSoup(html, 'html.parser')
        
        social_platforms = {
            'facebook': {'patterns': [r'facebook\.com', r'fb\.com'], 'icon_keywords': ['facebook', 'fb']},
            'twitter': {'patterns': [r'twitter\.com', r'x\.com'], 'icon_keywords': ['twitter', 'x-twitter']},
            'instagram': {'patterns': [r'instagram\.com'], 'icon_keywords': ['instagram', 'insta']},
            'linkedin': {'patterns': [r'linkedin\.com'], 'icon_keywords': ['linkedin']},
            'youtube': {'patterns': [r'youtube\.com', r'youtu\.be'], 'icon_keywords': ['youtube', 'yt']},
            'tiktok': {'patterns': [r'tiktok\.com'], 'icon_keywords': ['tiktok']},
            'pinterest': {'patterns': [r'pinterest\.com'], 'icon_keywords': ['pinterest']},
        }
        
        links = soup.find_all('a', href=True)
        found_platforms = []
        mismatched_links = []
        
        for link in links:
            href = link.get('href', '').lower()
            link_class = ' '.join(link.get('class', [])).lower() if link.get('class') else ''
            link_text = link.get_text(strip=True).lower()
            aria_label = (link.get('aria-label', '') or '').lower()
            title = (link.get('title', '') or '').lower()
            
            img = link.find('img')
            img_info = ''
            if img:
                img_info = f"{img.get('alt', '')} {img.get('class', '')} {img.get('src', '')}".lower()
            
            icon = link.find('i') or link.find('svg') or link.find('span', class_=lambda x: x and 'icon' in str(x).lower())
            icon_class = ''
            if icon:
                icon_class = ' '.join(icon.get('class', [])).lower() if icon.get('class') else ''
            
            context = f"{link_class} {link_text} {aria_label} {title} {img_info} {icon_class}"
            
            detected_platform = None
            for platform, config in social_platforms.items():
                for pattern in config['patterns']:
                    if re.search(pattern, href):
                        detected_platform = platform
                        found_platforms.append(platform)
                        self.social_links[platform] = href
                        break
                if detected_platform:
                    break
            
            if detected_platform:
                for other_platform, other_config in social_platforms.items():
                    if other_platform != detected_platform:
                        for keyword in other_config['icon_keywords']:
                            if keyword in context:
                                mismatched_links.append({
                                    'expected': other_platform,
                                    'actual': detected_platform,
                                    'href': href[:80]
                                })
                                break
            
            if '/login' in href or '/signin' in href or '/auth' in href:
                for platform, config in social_platforms.items():
                    if any(keyword in context for keyword in config['icon_keywords']):
                        issues.append({
                            'page_url': url,
                            'issue_type': 'social_login_redirect',
                            'platform': platform,
                            'href': href[:80],
                            'details': f'{platform.title()} link redirects to login page instead of profile',
                            'severity': 'high',
                            'recommendation': f'Update {platform} link to point to actual social profile'
                        })
        
        for mismatch in mismatched_links:
            issues.append({
                'page_url': url,
                'issue_type': 'social_link_mismatch',
                'expected_platform': mismatch['expected'],
                'actual_platform': mismatch['actual'],
                'href': mismatch['href'],
                'details': f'{mismatch["expected"].title()} icon/text links to {mismatch["actual"].title()} instead',
                'severity': 'high',
                'recommendation': f'Fix the {mismatch["expected"]} link - currently redirects to wrong platform'
            })
        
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
        Also checks if they are properly linked (mailto: and tel:)
        """
        issues = []
        soup = BeautifulSoup(html, 'html.parser')
        
        clean_soup = BeautifulSoup(html, 'html.parser')
        for script in clean_soup(["script", "style", "noscript"]):
            script.decompose()
        text_content = clean_soup.get_text(separator=' ', strip=True)
        
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        phone_pattern = r'\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'
        
        emails_found = re.findall(email_pattern, text_content)
        phones_found = re.findall(phone_pattern, text_content)
        
        mailto_links = soup.find_all('a', href=lambda x: x and x.startswith('mailto:'))
        tel_links = soup.find_all('a', href=lambda x: x and x.startswith('tel:'))
        
        mailto_emails = [link.get('href', '').replace('mailto:', '').split('?')[0] for link in mailto_links]
        tel_phones = [link.get('href', '').replace('tel:', '').replace('-', '').replace('.', '').replace(' ', '') for link in tel_links]
        
        if emails_found:
            unlinked_emails = []
            for email in set(emails_found):
                if email.lower() not in [m.lower() for m in mailto_emails]:
                    unlinked_emails.append(email)
            
            if unlinked_emails:
                issues.append({
                    'page_url': url,
                    'issue_type': 'email_not_linked',
                    'emails': unlinked_emails[:3],
                    'details': f'Email address(es) not linked with mailto: {", ".join(unlinked_emails[:3])}',
                    'severity': 'medium',
                    'recommendation': 'Wrap email addresses with <a href="mailto:email@example.com">'
                })
            else:
                issues.append({
                    'page_url': url,
                    'issue_type': 'email_properly_linked',
                    'details': f'Email addresses are properly linked: {", ".join(mailto_emails[:3])}',
                    'severity': 'info',
                    'status': 'pass'
                })
        else:
            issues.append({
                'page_url': url,
                'issue_type': 'missing_email',
                'details': 'No email address detected on page',
                'severity': 'medium',
                'recommendation': 'Add business email address for customer contact'
            })
        
        if phones_found:
            normalized_phones = [''.join(filter(str.isdigit, p)) for p in phones_found]
            unlinked_phones = []
            
            for i, phone in enumerate(phones_found):
                normalized = normalized_phones[i]
                is_linked = any(normalized in tel for tel in tel_phones)
                if not is_linked:
                    unlinked_phones.append(phone)
            
            if unlinked_phones:
                issues.append({
                    'page_url': url,
                    'issue_type': 'phone_not_linked',
                    'phones': list(set(unlinked_phones))[:3],
                    'details': f'Phone number(s) not linked with tel: {", ".join(list(set(unlinked_phones))[:3])}',
                    'severity': 'medium',
                    'recommendation': 'Wrap phone numbers with <a href="tel:+1XXXXXXXXXX">'
                })
            else:
                issues.append({
                    'page_url': url,
                    'issue_type': 'phone_properly_linked',
                    'details': f'Phone numbers are properly linked',
                    'severity': 'info',
                    'status': 'pass'
                })
        else:
            issues.append({
                'page_url': url,
                'issue_type': 'missing_phone',
                'details': 'No phone number detected on page',
                'severity': 'medium',
                'recommendation': 'Add business phone number for customer contact'
            })
        
        address_keywords = ['address', 'location', 'suite', 'building', 'street', 'avenue', 'road', 'blvd', 'drive']
        has_address = any(keyword in text_content.lower() for keyword in address_keywords)
        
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
