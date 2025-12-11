import re
from typing import Dict, List
from bs4 import BeautifulSoup
import logging

logger = logging.getLogger(__name__)

class EnhancedContentService:
    """
    Enhanced content validation service covering:
    - H4/H5 validation (ensure no H4/H5 tags exist per checklist)
    - Service areas detection
    - Spell checking (AI-powered)
    - CTA/button text SEO optimization
    """
    
    def __init__(self, ai_utils):
        self.ai_utils = ai_utils
        
    def check_heading_hierarchy_strict(self, html: str, url: str) -> List[Dict]:
        """
        Strict heading validation: No H4 or H5 tags allowed per checklist
        """
        issues = []
        soup = BeautifulSoup(html, 'html.parser')
        
        h4_tags = soup.find_all('h4')
        h5_tags = soup.find_all('h5')
        
        if h4_tags:
            issues.append({
                'page_url': url,
                'issue_type': 'forbidden_h4_tags',
                'count': len(h4_tags),
                'details': f'Found {len(h4_tags)} H4 tag(s) - H4 headings are not allowed per QA checklist',
                'severity': 'high'
            })
        
        if h5_tags:
            issues.append({
                'page_url': url,
                'issue_type': 'forbidden_h5_tags',
                'count': len(h5_tags),
                'details': f'Found {len(h5_tags)} H5 tag(s) - H5 headings are not allowed per QA checklist',
                'severity': 'high'
            })
            
        return issues
    
    def detect_service_areas(self, html: str, url: str) -> List[Dict]:
        """
        Detect service area statements like "Serving Phoenix, AZ" or "Service Area: Arizona"
        """
        issues = []
        soup = BeautifulSoup(html, 'html.parser')
        
        for script in soup(["script", "style", "noscript"]):
            script.decompose()
        
        text_content = soup.get_text(separator=' ', strip=True)
        
        service_area_patterns = [
            r'(?i)serv(?:ing|ice area[s]?)[:\s]+([A-Z][a-zA-Z\s,]+(?:AZ|AL|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY))',
            r'(?i)(?:we serve|serving|service area[s]?)[:\s]+([A-Z][a-zA-Z\s,]+)',
            r'(?i)proudly serving[:\s]+([A-Z][a-zA-Z\s,]+)',
            r'(?i)service area[s]?[:\s]*([A-Z][a-zA-Z\s,]+(?:County|City|Metro|Area))',
        ]
        
        found_areas = []
        for pattern in service_area_patterns:
            matches = re.finditer(pattern, text_content)
            for match in matches:
                found_areas.append(match.group(0))
        
        if found_areas:
            issues.append({
                'page_url': url,
                'issue_type': 'service_areas_detected',
                'areas': list(set(found_areas))[:5],
                'details': f'Found service area statements: {", ".join(list(set(found_areas))[:3])}',
                'severity': 'info',
                'status': 'pass'
            })
        
        return issues
    
    async def check_spelling(self, html: str, url: str) -> List[Dict]:
        """
        AI-powered spell checking for page content
        """
        issues = []
        soup = BeautifulSoup(html, 'html.parser')
        
        for script in soup(["script", "style", "noscript"]):
            script.decompose()
        
        content_elements = []
        for tag in soup.find_all(['h1', 'h2', 'h3', 'h6', 'p', 'li', 'span', 'div']):
            text = tag.get_text(strip=True)
            if text and len(text) > 10 and len(text) < 500:
                content_elements.append(text)
        
        if len(content_elements) > 20:
            content_elements = content_elements[:20]
        
        if not content_elements:
            return issues
        
        sample_text = '\n'.join(content_elements[:10])
        
        try:
            from openai import OpenAI
            
            client = OpenAI(
                base_url=self.ai_utils.openai_base_url,
                api_key=self.ai_utils.openai_api_key
            )
            
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a professional spell checker. Identify spelling errors in the provided text. Return ONLY a JSON array of errors with format: [{\"word\": \"misspelled\", \"correction\": \"corrected\", \"context\": \"sentence\"}]. If no errors, return []."
                    },
                    {
                        "role": "user",
                        "content": sample_text
                    }
                ],
                temperature=0.3,
                max_tokens=500
            )
            
            import json
            errors_text = response.choices[0].message.content.strip()
            
            if errors_text.startswith('[') and errors_text.endswith(']'):
                errors = json.loads(errors_text)
                
                if errors and len(errors) > 0:
                    error_details = [f'"{e.get("word", "")}" -> "{e.get("correction", "")}"' for e in errors[:5]]
                    issues.append({
                        'page_url': url,
                        'issue_type': 'spelling_errors',
                        'errors': errors[:5],
                        'count': len(errors),
                        'details': f'Found {len(errors)} spelling error(s): {", ".join(error_details)}',
                        'severity': 'medium'
                    })
                    
        except Exception as e:
            logger.error(f"Spell check failed: {e}")
        
        return issues
    
    async def validate_cta_button_text(self, html: str, url: str) -> List[Dict]:
        """
        Validate CTA and button text for SEO optimization
        Check for generic text like "Click here", "Learn more", "Read more", etc.
        """
        issues = []
        soup = BeautifulSoup(html, 'html.parser')
        
        generic_cta_patterns = [
            'click here', 'click', 'learn more', 'read more', 'more info',
            'more information', 'find out more', 'submit', 'go', 'here',
            'download', 'view', 'see more', 'explore', 'discover'
        ]
        
        buttons_with_class = soup.find_all(['button', 'a'], class_=True)
        buttons = [b for b in buttons_with_class if any(
            cls in str(b.get('class', '')).lower() for cls in ['btn', 'button', 'cta', 'call-to-action']
        )]
        
        buttons.extend(soup.find_all('a', href=True))
        
        generic_buttons = []
        for button in buttons:
            button_text = button.get_text(strip=True)
            if not button_text:
                continue
            text = button_text.lower()
            
            if len(text) > 50 or len(text) < 2:
                continue
            
            if text in generic_cta_patterns:
                href = button.get('href', 'N/A') if button.name == 'a' else 'N/A'
                generic_buttons.append({
                    'text': button.get_text(strip=True),
                    'href': href
                })
        
        if generic_buttons:
            unique_generics = {b['text']: b for b in generic_buttons}.values()
            issues.append({
                'page_url': url,
                'issue_type': 'generic_cta_text',
                'buttons': list(unique_generics)[:5],
                'count': len(list(unique_generics)),
                'details': f'Found {len(list(unique_generics))} button(s) with generic, non-SEO-optimized text: {", ".join([b["text"] for b in list(unique_generics)[:3]])}',
                'severity': 'medium',
                'recommendation': 'Use specific, action-oriented CTA text that describes the outcome (e.g., "Get Free Quote" instead of "Click Here")'
            })
        
        return issues
    
    async def run_all_content_checks(self, html: str, url: str) -> List[Dict]:
        """
        Run all enhanced content checks on a page
        """
        all_issues = []
        
        all_issues.extend(self.check_heading_hierarchy_strict(html, url))
        
        all_issues.extend(self.detect_service_areas(html, url))
        
        spelling_issues = await self.check_spelling(html, url)
        all_issues.extend(spelling_issues)
        
        cta_issues = await self.validate_cta_button_text(html, url)
        all_issues.extend(cta_issues)
        
        return all_issues
