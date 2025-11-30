import os
import base64
from openai import OpenAI
from typing import Dict, List, Optional
from bs4 import BeautifulSoup
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

class AIUtilsService:
    def __init__(self):
        self.openai_base_url = os.getenv('AI_INTEGRATIONS_OPENAI_BASE_URL')
        self.openai_api_key = os.getenv('AI_INTEGRATIONS_OPENAI_API_KEY')
        
        if not self.openai_base_url or not self.openai_api_key:
            raise ValueError("OpenAI credentials not found. Ensure Replit AI Integrations is set up.")
        
        self.client = OpenAI(
            base_url=self.openai_base_url,
            api_key=self.openai_api_key
        )
        self.business_context_cache = {}
    
    def extract_business_context(self, html_content: str, url: str) -> Dict[str, str]:
        """
        Extract comprehensive business context from website
        
        Returns:
        {
            'business_type': str,
            'industry': str,
            'services': str,
            'summary': str,
            'business_name': str
        }
        """
        if url in self.business_context_cache:
            return self.business_context_cache[url]
        
        soup = BeautifulSoup(html_content, 'html.parser')
        
        title = soup.find('title')
        title_text = title.get_text() if title else ''
        
        h1_tags = soup.find_all('h1', limit=3)
        h1_text = ' '.join([h1.get_text() for h1 in h1_tags])
        
        h2_tags = soup.find_all('h2', limit=5)
        h2_text = ' '.join([h2.get_text() for h2 in h2_tags])
        
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        meta_text = meta_desc.get('content', '') if meta_desc else ''
        
        paragraphs = soup.find_all('p', limit=10)
        para_text = ' '.join([p.get_text() for p in paragraphs])
        
        context_text = f"""
Title: {title_text}
H1 Headings: {h1_text}
H2 Headings: {h2_text}
Meta Description: {meta_text}
Content: {para_text[:800]}
"""
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": """You are an expert at analyzing websites. Extract key business information and provide it in JSON format with these exact keys:
- business_name: The company/business name
- business_type: What type of business (e.g., "restaurant", "law firm", "e-commerce")
- industry: The industry sector
- services: Main products/services offered
- summary: 1-2 sentence description"""
                    },
                    {
                        "role": "user",
                        "content": f"Analyze this website content:\n\n{context_text}"
                    }
                ],
                max_tokens=250,
                temperature=0.3,
                response_format={"type": "json_object"}
            )
            
            import json
            context = json.loads(response.choices[0].message.content)
            self.business_context_cache[url] = context
            return context
            
        except Exception as e:
            logger.error(f"Error extracting business context: {e}")
            default_context = {
                'business_name': 'Unknown',
                'business_type': 'Unknown',
                'industry': 'Unknown',
                'services': 'Unknown',
                'summary': 'Unable to determine business type'
            }
            self.business_context_cache[url] = default_context
            return default_context
    
    def analyze_image_with_vision(
        self, 
        image_path: str, 
        prompt: str,
        max_tokens: int = 300
    ) -> str:
        """
        Analyze an image using OpenAI Vision API
        
        Args:
            image_path: Path to the image file
            prompt: Question or analysis request about the image
            max_tokens: Maximum response length
            
        Returns:
            AI analysis result as string
        """
        try:
            with open(image_path, "rb") as image_file:
                image_data = base64.b64encode(image_file.read()).decode('utf-8')
            
            ext = Path(image_path).suffix.lower()
            mime_type = {
                '.jpg': 'image/jpeg',
                '.jpeg': 'image/jpeg',
                '.png': 'image/png',
                '.gif': 'image/gif',
                '.webp': 'image/webp'
            }.get(ext, 'image/jpeg')
            
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:{mime_type};base64,{image_data}"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=max_tokens,
                temperature=0.3
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            logger.error(f"Error analyzing image {image_path}: {e}")
            return f"Error: {str(e)}"
    
    def check_image_quality(self, image_path: str) -> Dict:
        """
        Check if an image is blurry, cropped, or low quality
        
        Returns:
        {
            'is_blurry': bool,
            'is_cropped': bool,
            'is_low_resolution': bool,
            'quality_score': float (0-1),
            'issues': List[str],
            'recommendations': str
        }
        """
        prompt = """Analyze this image for quality issues. Check for:
1. Blurriness or poor focus
2. Awkward cropping or cut-off subjects
3. Low resolution or pixelation
4. Poor lighting or exposure

Respond in JSON format with:
- is_blurry: true/false
- is_cropped: true/false  
- is_low_resolution: true/false
- quality_score: 0.0-1.0 (1.0 = perfect)
- issues: list of specific problems found
- recommendations: how to improve"""
        
        try:
            result = self.analyze_image_with_vision(image_path, prompt, max_tokens=200)
            import json
            quality_data = json.loads(result)
            return quality_data
        except Exception as e:
            logger.error(f"Error checking image quality: {e}")
            return {
                'is_blurry': False,
                'is_cropped': False,
                'is_low_resolution': False,
                'quality_score': 0.5,
                'issues': ['Unable to analyze'],
                'recommendations': 'Manual review recommended'
            }
    
    def check_business_name_consistency(
        self, 
        business_name: str, 
        page_texts: List[str]
    ) -> List[Dict]:
        """
        Check if business name is used consistently across pages
        
        Returns list of inconsistencies found
        """
        prompt = f"""The business name is: "{business_name}"

Check if this name appears consistently in these page texts. Look for:
- Typos or misspellings
- Inconsistent capitalization
- Different variations (e.g., "ABC Inc" vs "ABC Company")
- Missing or incorrect branding

Page texts:
{chr(10).join([f"Page {i+1}: {text[:200]}" for i, text in enumerate(page_texts[:5])])}

List any inconsistencies found. Respond with JSON array of issues."""
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a branding consistency expert. Identify name inconsistencies."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                max_tokens=300,
                temperature=0.2,
                response_format={"type": "json_object"}
            )
            
            import json
            result = json.loads(response.choices[0].message.content)
            return result.get('inconsistencies', [])
            
        except Exception as e:
            logger.error(f"Error checking name consistency: {e}")
            return []
    
    async def analyze_image_quality(self, image_url: str, page_url: str) -> Dict:
        """
        Analyze image quality from URL using OpenAI Vision API
        
        Args:
            image_url: URL of the image to analyze
            page_url: URL of the page containing the image
            
        Returns:
            Dict with quality analysis
        """
        try:
            import httpx
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(image_url)
                response.raise_for_status()
                image_data = base64.b64encode(response.content).decode('utf-8')
            
            mime_type = response.headers.get('content-type', 'image/jpeg')
            
            prompt = """Analyze this image for quality issues. Check for:
1. Blurriness or poor focus
2. Pixelation or low resolution
3. Poor lighting or exposure
4. Awkward cropping

Respond in JSON format with:
- is_high_quality: true/false
- quality_score: 0-100 (100 = perfect)
- issues: list of specific problems
- recommendation: brief suggestion"""
            
            vision_response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:{mime_type};base64,{image_data}"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=200,
                temperature=0.3
            )
            
            import json
            result = json.loads(vision_response.choices[0].message.content)
            return result
            
        except Exception as e:
            logger.error(f"Error analyzing image quality from URL {image_url}: {e}")
            return {
                'is_high_quality': True,
                'quality_score': 50,
                'issues': ['Unable to analyze'],
                'recommendation': 'Manual review recommended'
            }
    
    def analyze_typography_consistency(self, css_data: List[Dict]) -> Dict:
        """
        Analyze font sizes, spacing, and typography consistency
        
        css_data: List of {selector, font-size, line-height, margin, padding}
        
        Returns analysis of inconsistencies
        """
        prompt = f"""Analyze this CSS data for typography and spacing consistency issues:

{css_data[:50]}

Identify:
- Inconsistent font sizes (too many variations)
- Irregular spacing patterns
- Lack of design system/scale
- Accessibility issues (font too small)

Respond with JSON containing:
- has_issues: bool
- font_size_variations: int
- spacing_issues: list
- recommendations: str"""
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a design systems expert. Analyze CSS for consistency."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                max_tokens=250,
                temperature=0.3,
                response_format={"type": "json_object"}
            )
            
            import json
            return json.loads(response.choices[0].message.content)
            
        except Exception as e:
            logger.error(f"Error analyzing typography: {e}")
            return {
                'has_issues': False,
                'font_size_variations': 0,
                'spacing_issues': [],
                'recommendations': 'Unable to analyze'
            }
