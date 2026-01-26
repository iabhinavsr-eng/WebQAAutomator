import os
import base64
import json
import logging
from typing import Dict, List, Optional
from openai import OpenAI
from bs4 import BeautifulSoup
import re
from pathlib import Path

logger = logging.getLogger(__name__)

class NewsletterService:
    def __init__(self):
        self.openai_base_url = os.getenv('AI_INTEGRATIONS_OPENAI_BASE_URL')
        self.openai_api_key = os.getenv('AI_INTEGRATIONS_OPENAI_API_KEY')
        
        if not self.openai_base_url or not self.openai_api_key:
            raise ValueError("OpenAI credentials not found. Ensure Replit AI Integrations is set up.")
        
        self.client = OpenAI(
            base_url=self.openai_base_url,
            api_key=self.openai_api_key
        )
    
    async def analyze_newsletter(
        self, 
        html_content: str,
        images: List[Dict[str, str]] = None
    ) -> Dict:
        """
        Analyze newsletter quality including content-image matching
        
        Args:
            html_content: Full HTML of the newsletter
            images: List of {url: str, base64: str} for embedded images
            
        Returns:
            Comprehensive quality analysis
        """
        soup = BeautifulSoup(html_content, 'html.parser')
        
        text_content = self._extract_text_content(soup)
        inline_images = self._extract_inline_images(soup)
        
        all_images = inline_images + (images or [])
        
        overall_analysis = await self._analyze_overall_quality(text_content, soup)
        
        image_analyses = []
        if all_images:
            image_analyses = await self._analyze_content_image_matching(text_content, all_images[:10])
        
        layout_analysis = self._analyze_layout(soup)
        
        cta_analysis = self._analyze_ctas(soup)
        
        accessibility_analysis = self._analyze_accessibility(soup)
        
        overall_score = self._calculate_overall_score(
            overall_analysis, 
            image_analyses, 
            layout_analysis, 
            cta_analysis,
            accessibility_analysis
        )
        
        return {
            'overall_score': overall_score,
            'grade': self._score_to_grade(overall_score),
            'content_quality': overall_analysis,
            'image_analysis': image_analyses,
            'layout': layout_analysis,
            'cta_analysis': cta_analysis,
            'accessibility': accessibility_analysis,
            'summary': self._generate_summary(overall_score, overall_analysis, image_analyses),
            'recommendations': self._generate_recommendations(overall_analysis, image_analyses, layout_analysis, cta_analysis)
        }
    
    def _is_safe_url(self, url: str) -> bool:
        """Check if URL is safe to fetch (SSRF protection)"""
        from urllib.parse import urlparse
        import ipaddress
        import socket
        
        try:
            parsed = urlparse(url)
            
            if parsed.scheme not in ('http', 'https'):
                return False
            
            hostname = parsed.hostname
            if not hostname:
                return False
            
            if hostname in ('localhost', '127.0.0.1', '0.0.0.0', '::1'):
                return False
            
            try:
                ip = ipaddress.ip_address(hostname)
                if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                    return False
            except ValueError:
                try:
                    resolved_ips = socket.getaddrinfo(hostname, None, socket.AF_UNSPEC, socket.SOCK_STREAM)
                    for item in resolved_ips:
                        ip_str = item[4][0]
                        ip = ipaddress.ip_address(ip_str)
                        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                            return False
                except socket.gaierror:
                    return False
            
            return True
            
        except Exception:
            return False
    
    def _extract_text_content(self, soup: BeautifulSoup) -> str:
        """Extract readable text content from newsletter"""
        for element in soup(['script', 'style', 'head', 'title', 'meta']):
            element.decompose()
        
        text = soup.get_text(separator=' ', strip=True)
        text = re.sub(r'\s+', ' ', text)
        return text[:3000]
    
    def _extract_inline_images(self, soup: BeautifulSoup) -> List[Dict]:
        """Extract image information from newsletter HTML"""
        images = []
        for img in soup.find_all('img', src=True):
            src = img.get('src', '')
            alt = img.get('alt', '')
            
            if src.startswith('data:image'):
                match = re.match(r'data:image/(\w+);base64,(.+)', src)
                if match:
                    images.append({
                        'type': 'base64',
                        'format': match.group(1),
                        'data': match.group(2),
                        'alt': alt
                    })
            else:
                images.append({
                    'type': 'url',
                    'url': src,
                    'alt': alt
                })
        
        return images
    
    async def _analyze_overall_quality(self, text_content: str, soup: BeautifulSoup) -> Dict:
        """Analyze overall newsletter content quality"""
        try:
            subject = soup.find('title')
            subject_text = subject.get_text() if subject else ''
            
            prompt = f"""Analyze this newsletter content for quality:
Subject/Title: {subject_text[:100]}
Content:
{text_content[:2000]}

Evaluate and respond in JSON format:
{{
  "clarity_score": 0-100,
  "engagement_score": 0-100,
  "professionalism_score": 0-100,
  "spelling_grammar_score": 0-100,
  "cta_effectiveness_score": 0-100,
  "audience_fit_score": 0-100,
  "overall_cohesion_score": 0-100,
  "tone_analysis": "friendly/formal/promotional/informative/other",
  "key_message": "Brief summary of the newsletter's core message",
  "cta_text": "The call-to-action used, if any",
  "issues": ["List specific problems with content, structure, tone, clarity, grammar, etc."],
  "strengths": ["List of strong points in clarity, engagement, tone, etc."]
}}"""
            
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert email marketing analyst. Provide detailed, actionable newsletter analysis."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                max_tokens=400,
                temperature=0.3,
                response_format={"type": "json_object"}
            )
            
            return json.loads(response.choices[0].message.content)
            
        except Exception as e:
            logger.error(f"Error analyzing content quality: {e}")
            return {
                'clarity_score': 50,
                'engagement_score': 50,
                'professionalism_score': 50,
                'spelling_grammar_score': 50,
                'cta_effectiveness_score': 50,
                'audience_fit_score': 50,
                'overall_cohesion_score': 50,
                'tone_analysis': 'unknown',
                'key_message': 'Unable to determine',
                'cta_text': '',
                'issues': ['Analysis failed'],
                'strengths': []
            }
    
    async def _analyze_content_image_matching(
        self, 
        text_content: str, 
        images: List[Dict]
    ) -> List[Dict]:
        """Analyze whether images match the newsletter content"""
        results = []
        
        for i, image in enumerate(images[:5]):
            try:
                if image.get('type') == 'base64':
                    image_data = image.get('data', '')
                    mime_type = f"image/{image.get('format', 'jpeg')}"
                elif image.get('type') == 'url' and image.get('url'):
                    img_url = image['url']
                    if not self._is_safe_url(img_url):
                        results.append({
                            'image_index': i + 1,
                            'url': img_url[:80],
                            'status': 'error',
                            'error': 'URL not allowed for security reasons'
                        })
                        continue
                    
                    import httpx
                    async with httpx.AsyncClient(timeout=10.0) as client:
                        try:
                            resp = await client.get(img_url)
                            resp.raise_for_status()
                            image_data = base64.b64encode(resp.content).decode('utf-8')
                            mime_type = resp.headers.get('content-type', 'image/jpeg')
                        except:
                            results.append({
                                'image_index': i + 1,
                                'url': img_url[:80],
                                'status': 'error',
                                'error': 'Could not fetch image'
                            })
                            continue
                else:
                    continue
                
                prompt = f"""Analyze this image in the context of the newsletter content:
Newsletter text excerpt: {text_content[:800]}

Evaluate the image and respond in JSON:
{{
  "content_match_score": 0-100,
  "relevance": "highly relevant/somewhat relevant/not relevant/misleading",
  "image_description": "Brief description of what the image shows",
  "quality_score": 0-100,
  "engagement_boost_score": 0-100,
  "text_image_synergy_score": 0-100,
  "issues": ["Any problems with the image (e.g., low resolution, off-brand, generic, unclear)"],
  "recommendation": "Specific, actionable suggestion for improving the image or replacing it"
}}"""
                
                response = self.client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {
                            "role": "system",
                            "content": "You are an expert newsletter analyst. Always respond with valid JSON."
                        },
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
                    max_tokens=300,
                    temperature=0.3,
                    response_format={"type": "json_object"}
                )
                
                analysis = json.loads(response.choices[0].message.content)
                analysis['image_index'] = i + 1
                analysis['url'] = image.get('url', 'embedded')[:80]
                analysis['alt_text'] = image.get('alt', '')
                analysis['status'] = 'analyzed'
                results.append(analysis)
                
            except Exception as e:
                logger.error(f"Error analyzing image {i}: {e}")
                results.append({
                    'image_index': i + 1,
                    'url': image.get('url', 'embedded')[:80],
                    'status': 'error',
                    'error': str(e)[:100]
                })
        
        return results
    
    def _analyze_layout(self, soup: BeautifulSoup) -> Dict:
        """Analyze newsletter layout structure"""
        tables = len(soup.find_all('table'))
        divs = len(soup.find_all('div'))
        images = len(soup.find_all('img'))
        links = len(soup.find_all('a'))
        headings = len(soup.find_all(['h1', 'h2', 'h3', 'h4']))
        paragraphs = len(soup.find_all('p'))
        
        has_header = bool(soup.find(['header', 'table']) or soup.find('img', alt=lambda x: x and 'logo' in x.lower() if x else False))
        has_footer = bool(soup.find('footer') or soup.find(string=re.compile(r'unsubscribe', re.I)))
        
        layout_score = 70
        issues = []
        
        if headings == 0:
            layout_score -= 15
            issues.append('No headings found - add headings for better structure')
        
        if images == 0:
            layout_score -= 10
            issues.append('No images - consider adding visuals')
        elif images > 15:
            layout_score -= 5
            issues.append('Too many images may slow loading')
        
        if links == 0:
            layout_score -= 10
            issues.append('No links found - add call-to-action links')
        
        if not has_footer:
            layout_score -= 10
            issues.append('No footer/unsubscribe link detected')
        
        return {
            'layout_score': max(0, min(100, layout_score)),
            'structure': {
                'tables': tables,
                'images': images,
                'links': links,
                'headings': headings,
                'paragraphs': paragraphs
            },
            'has_header': has_header,
            'has_footer': has_footer,
            'issues': issues
        }
    
    def _analyze_ctas(self, soup: BeautifulSoup) -> Dict:
        """Analyze call-to-action buttons and links"""
        cta_keywords = ['buy', 'shop', 'get', 'start', 'try', 'learn', 'discover', 'join', 'sign up', 'subscribe', 'download', 'read more', 'click here', 'order', 'book']
        
        buttons = soup.find_all(['button', 'a'], string=lambda text: any(kw in text.lower() for kw in cta_keywords) if text else False)
        
        styled_ctas = soup.find_all(['a', 'button'], style=lambda x: x and ('background' in x.lower() or 'button' in x.lower()) if x else False)
        
        all_ctas = list(set(buttons + styled_ctas))
        
        cta_texts = [cta.get_text(strip=True)[:50] for cta in all_ctas[:10]]
        
        issues = []
        score = 70
        
        if len(all_ctas) == 0:
            score -= 30
            issues.append('No clear call-to-action found')
        elif len(all_ctas) == 1:
            score += 10
        elif len(all_ctas) > 5:
            score -= 10
            issues.append('Too many CTAs may confuse readers')
        
        vague_ctas = [cta for cta in cta_texts if cta.lower() in ['click here', 'read more', 'learn more']]
        if vague_ctas:
            score -= 10
            issues.append(f'Vague CTA text: {", ".join(vague_ctas)}')
        
        return {
            'cta_count': len(all_ctas),
            'cta_texts': cta_texts,
            'score': max(0, min(100, score)),
            'issues': issues
        }
    
    def _analyze_accessibility(self, soup: BeautifulSoup) -> Dict:
        """Analyze newsletter accessibility"""
        issues = []
        score = 80
        
        images = soup.find_all('img')
        missing_alt = [img.get('src', '')[:50] for img in images if not img.get('alt')]
        if missing_alt:
            score -= min(30, len(missing_alt) * 5)
            issues.append(f'{len(missing_alt)} images missing alt text')
        
        links = soup.find_all('a')
        empty_links = [a for a in links if not a.get_text(strip=True) and not a.find('img')]
        if empty_links:
            score -= min(20, len(empty_links) * 5)
            issues.append(f'{len(empty_links)} links have no text')
        
        return {
            'score': max(0, min(100, score)),
            'missing_alt_count': len(missing_alt),
            'empty_links_count': len(empty_links),
            'issues': issues
        }
    
    def _calculate_overall_score(
        self,
        content_analysis: Dict,
        image_analyses: List[Dict],
        layout: Dict,
        cta: Dict,
        accessibility: Dict
    ) -> int:
        """Calculate overall newsletter quality score"""
        content_scores = [
            content_analysis.get('clarity_score', 50),
            content_analysis.get('engagement_score', 50),
            content_analysis.get('professionalism_score', 50),
            content_analysis.get('spelling_grammar_score', 50)
        ]
        content_avg = sum(content_scores) / len(content_scores)
        
        if image_analyses:
            image_scores = [
                a.get('content_match_score', 50) 
                for a in image_analyses 
                if a.get('status') == 'analyzed'
            ]
            image_avg = sum(image_scores) / len(image_scores) if image_scores else 50
        else:
            image_avg = 50
        
        layout_score = layout.get('layout_score', 50)
        cta_score = cta.get('score', 50)
        access_score = accessibility.get('score', 50)
        
        overall = (
            content_avg * 0.35 +
            image_avg * 0.25 +
            layout_score * 0.15 +
            cta_score * 0.15 +
            access_score * 0.10
        )
        
        return round(overall)
    
    def _score_to_grade(self, score: int) -> str:
        """Convert numeric score to letter grade"""
        if score >= 90:
            return 'A'
        elif score >= 80:
            return 'B'
        elif score >= 70:
            return 'C'
        elif score >= 60:
            return 'D'
        else:
            return 'F'
    
    def _generate_summary(
        self, 
        score: int, 
        content_analysis: Dict, 
        image_analyses: List[Dict]
    ) -> str:
        """Generate human-readable summary"""
        grade = self._score_to_grade(score)
        
        tone = content_analysis.get('tone_analysis', 'unknown')
        message = content_analysis.get('key_message', 'Not determined')
        
        image_match_summary = "No images analyzed"
        if image_analyses:
            analyzed = [a for a in image_analyses if a.get('status') == 'analyzed']
            if analyzed:
                avg_match = sum(a.get('content_match_score', 0) for a in analyzed) / len(analyzed)
                if avg_match >= 80:
                    image_match_summary = "Images strongly match content"
                elif avg_match >= 60:
                    image_match_summary = "Images somewhat match content"
                else:
                    image_match_summary = "Images may not match content well"
        
        return f"Newsletter Quality: {grade} ({score}/100). Tone: {tone}. {image_match_summary}. Main message: {message[:100]}"
    
    def _generate_recommendations(
        self,
        content_analysis: Dict,
        image_analyses: List[Dict],
        layout: Dict,
        cta: Dict
    ) -> List[str]:
        """Generate actionable recommendations"""
        recommendations = []
        
        if content_analysis.get('clarity_score', 100) < 70:
            recommendations.append("Improve message clarity - make the main point more obvious")
        
        if content_analysis.get('engagement_score', 100) < 70:
            recommendations.append("Increase engagement - add compelling hooks or personalization")
        
        for issue in content_analysis.get('issues', [])[:3]:
            recommendations.append(f"Content: {issue}")
        
        for img in image_analyses:
            if img.get('status') == 'analyzed' and img.get('content_match_score', 100) < 60:
                rec = img.get('recommendation', 'Review image relevance')
                recommendations.append(f"Image {img.get('image_index', '?')}: {rec}")
        
        recommendations.extend(layout.get('issues', [])[:2])
        recommendations.extend(cta.get('issues', [])[:2])
        
        return recommendations[:10]
