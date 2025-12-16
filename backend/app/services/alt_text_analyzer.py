import os
from openai import OpenAI
from typing import Dict, List, Optional
from bs4 import BeautifulSoup
from .image_classifier import ImageClassification, ImageIntent, FilenameType

class AltTextAnalyzer:
    def __init__(self):
        base_url = os.getenv('AI_INTEGRATIONS_OPENAI_BASE_URL')
        api_key = os.getenv('AI_INTEGRATIONS_OPENAI_API_KEY')
        
        if not base_url or not api_key:
            raise ValueError("OpenAI credentials not found. Ensure Replit AI Integrations is set up.")
        
        self.client = OpenAI(
            base_url=base_url,
            api_key=api_key
        )
        self.business_context = None
    
    def extract_business_context(self, html_content: str, url: str) -> str:
        """Extract business context from homepage to understand the industry/business type"""
        soup = BeautifulSoup(html_content, 'html.parser')
        
        title = soup.find('title')
        title_text = title.get_text() if title else ''
        
        h1_tags = soup.find_all('h1', limit=3)
        h1_text = ' '.join([h1.get_text() for h1 in h1_tags])
        
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        meta_text = meta_desc.get('content', '') if meta_desc else ''
        
        paragraphs = soup.find_all('p', limit=5)
        para_text = ' '.join([p.get_text() for p in paragraphs])
        
        context_text = f"Title: {title_text}\nHeadings: {h1_text}\nDescription: {meta_text}\nContent: {para_text[:500]}"
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert at analyzing websites. Based on the provided content, identify the business type, industry, and main products/services in 1-2 sentences. Be specific and concise."
                    },
                    {
                        "role": "user",
                        "content": f"Analyze this website content and tell me what kind of business this is:\n\n{context_text}"
                    }
                ],
                max_tokens=150,
                temperature=0.3
            )
            
            self.business_context = response.choices[0].message.content.strip()
            return self.business_context
        except Exception as e:
            print(f"Error extracting business context: {e}")
            self.business_context = "Unknown business type"
            return self.business_context
    
    def analyze_alt_text_quality(self, alt_text: str, image_src: str, page_context: str = "", classification: Optional[ImageClassification] = None) -> Dict:
        """
        Analyze the quality of alt text and provide recommendations
        
        Returns:
        {
            'is_poor_quality': bool,
            'reason': str,
            'recommendation': str,
            'severity': str,
            'status': str  # PASS, INFO, WARN, FAIL
        }
        """
        if classification and classification.skip_alt_check:
            return {
                'is_poor_quality': False,
                'reason': classification.classification_reason,
                'recommendation': '',
                'severity': 'none',
                'status': 'PASS'
            }
        
        if not alt_text or alt_text.strip() == '':
            return {
                'is_poor_quality': True,
                'reason': 'Missing ALT text on a content image that conveys information',
                'recommendation': 'Add a descriptive alt attribute for accessibility',
                'severity': 'high',
                'status': 'FAIL'
            }
        
        alt_lower = alt_text.lower().strip()
        
        generic_patterns = [
            'image', 'img', 'photo', 'picture', 'graphic', 'banner',
            'logo', 'icon', 'button', 'header', 'footer',
            'untitled', 'img_', 'dsc', 'screenshot', 'attachment'
        ]
        
        is_generic = any(pattern in alt_lower for pattern in generic_patterns)
        is_filename = any(ext in alt_lower for ext in ['.jpg', '.png', '.gif', '.webp', '.jpeg', '.svg'])
        is_very_short = len(alt_text.strip()) < 3
        is_just_numbers = alt_text.strip().replace('-', '').replace('_', '').isdigit()
        
        if is_filename or is_just_numbers or is_very_short:
            return {
                'is_poor_quality': True,
                'reason': f'Generic/non-descriptive alt text: "{alt_text}"',
                'recommendation': self._get_ai_recommendation(alt_text, image_src, 'filename or generic text'),
                'severity': 'medium',
                'status': 'WARN'
            }
        
        if is_generic and not self.business_context:
            return {
                'is_poor_quality': True,
                'reason': f'Generic alt text: "{alt_text}"',
                'recommendation': 'Use more descriptive, specific alt text that describes what the image shows',
                'severity': 'low',
                'status': 'INFO'
            }
        
        if is_generic and self.business_context:
            return {
                'is_poor_quality': True,
                'reason': f'Generic alt text that could be more SEO-optimized: "{alt_text}"',
                'recommendation': self._get_ai_recommendation(alt_text, image_src, 'generic'),
                'severity': 'medium',
                'status': 'WARN'
            }
        
        if self.business_context and len(alt_text.strip()) > 10:
            quality_check = self._check_relevance_with_ai(alt_text, image_src)
            if quality_check['is_poor_quality']:
                return quality_check
        
        return {
            'is_poor_quality': False,
            'reason': 'Alt text appears appropriate',
            'recommendation': '',
            'severity': 'none',
            'status': 'PASS'
        }
    
    def _get_ai_recommendation(self, current_alt: str, image_src: str, issue_type: str) -> str:
        """Get AI-powered recommendation for better alt text"""
        if not self.business_context:
            return f'Replace "{current_alt}" with descriptive text explaining what the image shows'
        
        try:
            prompt = f"""Business Context: {self.business_context}

Current alt text: "{current_alt}"
Image source: {image_src}
Issue: {issue_type}

Suggest a better, SEO-optimized alt text (max 12 words) that:
1. Describes the image clearly
2. Is relevant to the business type
3. Includes relevant keywords naturally
4. Avoids keyword stuffing

Provide only the suggested alt text, nothing else."""

            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": "You are an SEO expert specializing in image optimization. Provide concise, SEO-friendly alt text suggestions."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                max_tokens=50,
                temperature=0.5
            )
            
            suggestion = response.choices[0].message.content.strip()
            return f'Suggested: "{suggestion}"'
        except Exception as e:
            print(f"Error getting AI recommendation: {e}")
            return f'Use descriptive alt text relevant to {self.business_context}'
    
    def _check_relevance_with_ai(self, alt_text: str, image_src: str) -> Dict:
        """Use AI to check if alt text is relevant to the business context"""
        if not self.business_context:
            return {'is_poor_quality': False, 'reason': '', 'recommendation': '', 'severity': 'none', 'status': 'PASS'}
        
        try:
            prompt = f"""Business Context: {self.business_context}

Alt text: "{alt_text}"
Image source: {image_src}

Is this alt text relevant and helpful for this business? Does it seem mismatched or could it be significantly improved for SEO?

Answer with only: GOOD, POOR, or IMPROVE

If POOR or IMPROVE, also provide a brief reason (one sentence) and a better suggestion."""

            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": "You are an SEO expert. Evaluate alt text quality concisely."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                max_tokens=100,
                temperature=0.3
            )
            
            result = response.choices[0].message.content.strip()
            
            if result.startswith('POOR') or result.startswith('IMPROVE'):
                lines = result.split('\n')
                reason = lines[1] if len(lines) > 1 else 'Could be more relevant to business'
                suggestion = lines[2] if len(lines) > 2 else self._get_ai_recommendation(alt_text, image_src, 'relevance')
                
                return {
                    'is_poor_quality': True,
                    'reason': f'Alt text could be more relevant: "{alt_text}" - {reason}',
                    'recommendation': suggestion,
                    'severity': 'low' if result.startswith('IMPROVE') else 'medium',
                    'status': 'INFO' if result.startswith('IMPROVE') else 'WARN'
                }
            
            return {'is_poor_quality': False, 'reason': '', 'recommendation': '', 'severity': 'none', 'status': 'PASS'}
        except Exception as e:
            print(f"Error checking relevance: {e}")
            return {'is_poor_quality': False, 'reason': '', 'recommendation': '', 'severity': 'none', 'status': 'PASS'}
    
    def batch_analyze_images(self, images_data: List[Dict]) -> List[Dict]:
        """
        Analyze multiple images for alt text quality
        
        images_data: List of dicts with keys: alt_text, src, page_url, classification (optional)
        
        Returns: List of issues found
        """
        issues = []
        
        for img_data in images_data:
            classification = img_data.get('classification')
            analysis = self.analyze_alt_text_quality(
                img_data.get('alt_text', ''),
                img_data.get('src', ''),
                img_data.get('page_context', ''),
                classification
            )
            
            if analysis['is_poor_quality']:
                issues.append({
                    'alt_text': img_data.get('alt_text', ''),
                    'image_src': img_data.get('src', ''),
                    'page_url': img_data.get('page_url', ''),
                    'reason': analysis['reason'],
                    'recommendation': analysis['recommendation'],
                    'severity': analysis['severity'],
                    'status': analysis.get('status', 'WARN')
                })
        
        return issues
