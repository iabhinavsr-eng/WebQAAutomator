import re
from typing import Dict, List, Optional
from bs4 import BeautifulSoup
from difflib import SequenceMatcher
import logging

logger = logging.getLogger(__name__)

class BrandConsistencyService:
    def __init__(self, ai_utils):
        """
        Initialize with AI utilities service for business context extraction
        """
        self.ai_utils = ai_utils
        self.business_name = None
        self.business_context = None
        
    def extract_business_name(self, homepage_html: str, homepage_url: str) -> str:
        """
        Extract the official business name from homepage
        """
        context = self.ai_utils.extract_business_context(homepage_html, homepage_url)
        self.business_context = context
        self.business_name = context.get('business_name', 'Unknown')
        
        logger.info(f"Extracted business name: {self.business_name}")
        return self.business_name
    
    def check_page_consistency(self, page_html: str, page_url: str) -> List[Dict]:
        """
        Check a single page for business name inconsistencies
        
        Returns list of issues found on this page
        """
        if not self.business_name or self.business_name == 'Unknown':
            return []
        
        soup = BeautifulSoup(page_html, 'html.parser')
        
        for script in soup(["script", "style", "noscript"]):
            script.decompose()
        
        text_content = soup.get_text(separator=' ', strip=True)
        
        issues = []
        
        base_name = self.business_name.lower().strip()
        
        variations = self._find_name_variations(text_content)
        
        for variation in variations:
            variation_lower = variation.lower().strip()
            
            # Skip exact matches (case-insensitive)
            if variation_lower == base_name:
                continue
            
            # Already filtered by _find_name_variations (70-99% similar)
            # Just add to issues - no additional filtering needed
            similarity = SequenceMatcher(None, base_name, variation_lower).ratio()
            
            issues.append({
                'page_url': page_url,
                'expected': self.business_name,
                'found': variation,
                'similarity': round(similarity, 2),
                'issue_type': self._classify_issue(self.business_name, variation),
                'severity': 'high' if similarity < 0.85 else 'medium'
            })
        
        return issues
    
    def _find_name_variations(self, text: str) -> List[str]:
        """
        Find potential business name mentions in text using fuzzy matching
        """
        if not self.business_name:
            return []
        
        name_lower = self.business_name.lower()
        name_length = len(name_lower)
        name_words = set(name_lower.split())
        
        # Common words to exclude (verbs, prepositions, etc.)
        common_words = {'the', 'and', 'or', 'but', 'for', 'with', 'about', 'as', 'by', 'to', 'in', 'on', 'at', 
                       'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 
                       'did', 'will', 'would', 'should', 'could', 'may', 'might', 'can', 'get', 'got', 'make',
                       'take', 'go', 'come', 'see', 'know', 'think', 'find', 'give', 'use', 'tell', 'ask'}
        
        # Tokenize text into potential phrases
        words = text.split()
        potential_variations = []
        
        # Create n-grams for potential name matches
        max_words = min(len(self.business_name.split()) + 2, 5)
        
        for i in range(len(words)):
            for word_count in range(1, max_words + 1):
                if i + word_count <= len(words):
                    phrase = ' '.join(words[i:i + word_count])
                    phrase_lower = phrase.lower()
                    phrase_words = set(phrase_lower.split())
                    
                    # Skip very short or very long phrases
                    if len(phrase) < 3 or len(phrase) > name_length * 2:
                        continue
                    
                    # Skip if phrase contains only common words
                    if phrase_words.issubset(common_words):
                        continue
                    
                    # Require at least one word overlap with business name
                    if not phrase_words.intersection(name_words):
                        continue
                    
                    # Check similarity using SequenceMatcher (increased threshold to 85%)
                    similarity = SequenceMatcher(None, name_lower, phrase_lower).ratio()
                    
                    # Only flag high similarity variations (85-99%)
                    if 0.85 <= similarity < 1.0:
                        potential_variations.append(phrase)
        
        # Remove duplicates and return
        return list(set(potential_variations))
    
    def _classify_issue(self, expected: str, found: str) -> str:
        """
        Classify the type of inconsistency
        """
        if expected.lower() == found.lower():
            return 'capitalization_difference'
        
        if expected.replace(' ', '') == found.replace(' ', ''):
            return 'spacing_difference'
        
        if self._is_typo(expected, found):
            return 'possible_typo'
        
        if expected in found or found in expected:
            return 'partial_match'
        
        return 'variant_name'
    
    def _is_typo(self, expected: str, found: str) -> bool:
        """
        Check if variation is likely a typo
        """
        if abs(len(expected) - len(found)) > 3:
            return False
        
        similarity = SequenceMatcher(None, expected.lower(), found.lower()).ratio()
        return similarity > 0.85
    
    def check_service_area(self, page_html: str, page_url: str) -> Optional[Dict]:
        """
        Check if page contains service area/location information
        
        Returns service area info if found, None otherwise
        """
        soup = BeautifulSoup(page_html, 'html.parser')
        text_content = soup.get_text(separator=' ', strip=True)
        
        location_patterns = [
            r'serving\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
            r'located\s+in\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
            r'service\s+area[s]?:\s*([A-Z][a-z]+(?:,\s*[A-Z][a-z]+)*)',
            r'we\s+serve\s+([A-Z][a-z]+(?:\s+(?:and|&|\|)\s+[A-Z][a-z]+)*)',
            r'areas?\s+served:\s*([A-Z][a-z]+(?:,\s*[A-Z][a-z]+)*)',
            r'(?:city|cities|town|area)[s]?:\s*([A-Z][a-z]+(?:,\s*[A-Z][a-z]+)*)'
        ]
        
        locations_found = []
        for pattern in location_patterns:
            matches = re.findall(pattern, text_content)
            locations_found.extend(matches)
        
        if locations_found:
            return {
                'page_url': page_url,
                'locations': list(set(locations_found)),
                'has_service_area': True
            }
        
        return None
    
    def check_lead_magnet_redirect(self, page_html: str, page_url: str) -> List[Dict]:
        """
        Check if lead magnet buttons/CTAs redirect to blog posts or resources
        
        Returns list of lead magnet buttons and their targets
        """
        soup = BeautifulSoup(page_html, 'html.parser')
        
        lead_magnet_patterns = [
            'download', 'free guide', 'get the guide', 'ebook', 'e-book',
            'whitepaper', 'checklist', 'template', 'resource', 'toolkit'
        ]
        
        issues = []
        
        buttons = soup.find_all(['a', 'button'], string=re.compile('|'.join(lead_magnet_patterns), re.IGNORECASE))
        
        for button in buttons:
            button_text = button.get_text(strip=True)
            
            if button.name == 'a':
                href = button.get('href', '')
                
                is_blog = any(keyword in href.lower() for keyword in ['blog', 'resource', 'article', 'guide', 'download'])
                
                issues.append({
                    'page_url': page_url,
                    'button_text': button_text,
                    'target_url': href,
                    'redirects_to_blog': is_blog,
                    'status': 'pass' if is_blog else 'fail'
                })
        
        return issues
    
    def batch_check_consistency(self, pages_data: List[Dict]) -> Dict:
        """
        Check consistency across all pages
        
        pages_data: List of {'url': str, 'html': str}
        
        Returns:
        {
            'business_name': str,
            'total_pages_checked': int,
            'inconsistencies': List[Dict],
            'service_areas': List[Dict],
            'lead_magnets': List[Dict]
        }
        """
        if not pages_data:
            return {
                'business_name': 'Unknown',
                'total_pages_checked': 0,
                'inconsistencies': [],
                'service_areas': [],
                'lead_magnets': []
            }
        
        homepage = pages_data[0]
        self.extract_business_name(homepage['html'], homepage['url'])
        
        all_inconsistencies = []
        all_service_areas = []
        all_lead_magnets = []
        
        for page_data in pages_data:
            page_inconsistencies = self.check_page_consistency(
                page_data['html'], 
                page_data['url']
            )
            all_inconsistencies.extend(page_inconsistencies)
            
            service_area = self.check_service_area(
                page_data['html'],
                page_data['url']
            )
            if service_area:
                all_service_areas.append(service_area)
            
            lead_magnets = self.check_lead_magnet_redirect(
                page_data['html'],
                page_data['url']
            )
            all_lead_magnets.extend(lead_magnets)
        
        return {
            'business_name': self.business_name,
            'business_context': self.business_context,
            'total_pages_checked': len(pages_data),
            'inconsistencies': all_inconsistencies,
            'service_areas': all_service_areas,
            'lead_magnets': all_lead_magnets
        }
