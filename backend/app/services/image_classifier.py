"""
Image Classifier Service

Intelligent classification of images to reduce false positives in SEO and accessibility checks.
Distinguishes between decorative and content images based on DOM context, attributes, and placement.

Classification Dimensions:
- image.type: "decorative_background" | "inline_image"
- image.intent: "decorative" | "content"
- image.semantic_role: "decorative" | "informational"
"""

import re
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
from bs4 import Tag


class ImageType(Enum):
    DECORATIVE_BACKGROUND = "decorative_background"
    INLINE_IMAGE = "inline_image"


class ImageIntent(Enum):
    DECORATIVE = "decorative"
    CONTENT = "content"


class SemanticRole(Enum):
    DECORATIVE = "decorative"
    INFORMATIONAL = "informational"


class FilenameType(Enum):
    DESCRIPTIVE = "descriptive"
    SYSTEM_GENERATED = "system_generated"


@dataclass
class ImageClassification:
    image_type: ImageType
    intent: ImageIntent
    semantic_role: SemanticRole
    filename_type: FilenameType
    seo_score: int
    skip_alt_check: bool
    skip_filename_check: bool
    classification_reason: str


class ImageClassifier:
    DECORATIVE_PARENT_PATTERNS = [
        'hero', 'banner', 'slider', 'carousel', 'background', 'bg-',
        'parallax', 'overlay', 'backdrop', 'cover', 'jumbotron',
        'splash', 'header-image', 'header-bg', 'masthead'
    ]
    
    UI_ELEMENT_PATTERNS = [
        'mockup', 'animation', 'loader', 'spinner', 'preloader',
        'placeholder', 'skeleton', 'lazy', 'blur', 'preview-',
        'thumbnail-placeholder', 'loading'
    ]
    
    CONTENT_PARENT_PATTERNS = [
        'article', 'blog', 'post', 'content', 'main', 'body',
        'service', 'product', 'portfolio', 'gallery', 'team',
        'about', 'case-study', 'testimonial', 'project', 'work',
        'entry', 'description', 'detail', 'feature-content'
    ]
    
    ICON_PATTERNS = [
        'icon', 'ico-', '-icon', 'fa-', 'fas', 'far', 'fab', 'fal', 'fad',
        'material-icons', 'glyphicon', 'sprite', 'svg-icon', 'feather-'
    ]
    
    SYSTEM_FILENAME_PATTERNS = [
        r'^\d+$',
        r'^[a-f0-9]{8,}$',
        r'^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$',
        r'^img[_-]?\d+',
        r'^image[_-]?\d+',
        r'^photo[_-]?\d+',
        r'^dsc[_-]?\d+',
        r'^img_\d{4}',
        r'^[A-Z]{3,4}[_-]?\d{4,}',
        r'^\d{10,}',
        r'^wp-image-\d+',
        r'^attachment[_-]?\d+',
        r'^media[_-]?\d+',
        r'^file[_-]?\d+',
        r'^upload[_-]?\d+',
        r'.*-\d{3,}x\d{3,}',
        r'.*_\d{3,}x\d{3,}',
    ]
    
    def __init__(self):
        pass
    
    def classify_image(self, img: Tag, page_context: Optional[str] = None) -> ImageClassification:
        """
        Classify an image based on its DOM context, attributes, and placement.
        
        Returns an ImageClassification with:
        - image_type: decorative_background or inline_image
        - intent: decorative or content
        - semantic_role: decorative or informational
        - filename_type: descriptive or system_generated
        - seo_score: 0-10 SEO relevance score
        - skip_alt_check: whether to skip alt text validation
        - skip_filename_check: whether to skip filename SEO check
        - classification_reason: explanation for the classification
        """
        image_type = self._determine_image_type(img)
        semantic_role = self._determine_semantic_role(img)
        intent = self._determine_intent(img, image_type, semantic_role)
        filename_type = self._determine_filename_type(img)
        seo_score = self._calculate_seo_score(img, intent, page_context)
        
        skip_alt_check = (
            image_type == ImageType.DECORATIVE_BACKGROUND or
            intent == ImageIntent.DECORATIVE or
            semantic_role == SemanticRole.DECORATIVE
        )
        
        skip_filename_check = (
            intent == ImageIntent.DECORATIVE or
            seo_score < 5
        )
        
        classification_reason = self._generate_classification_reason(
            image_type, intent, semantic_role, skip_alt_check
        )
        
        return ImageClassification(
            image_type=image_type,
            intent=intent,
            semantic_role=semantic_role,
            filename_type=filename_type,
            seo_score=seo_score,
            skip_alt_check=skip_alt_check,
            skip_filename_check=skip_filename_check,
            classification_reason=classification_reason
        )
    
    def _determine_image_type(self, img: Tag) -> ImageType:
        """Determine if image is a background or inline image"""
        style = img.get('style', '')
        if 'background' in style.lower():
            return ImageType.DECORATIVE_BACKGROUND
        
        parent = img.parent
        if parent:
            parent_style = parent.get('style', '')
            if 'background-image' in parent_style.lower():
                return ImageType.DECORATIVE_BACKGROUND
        
        return ImageType.INLINE_IMAGE
    
    def _determine_semantic_role(self, img: Tag) -> SemanticRole:
        """Determine semantic role based on WCAG attributes"""
        alt_text = img.get('alt')
        if alt_text == '':
            return SemanticRole.DECORATIVE
        
        if img.get('role') == 'presentation':
            return SemanticRole.DECORATIVE
        
        if img.get('aria-hidden') == 'true':
            return SemanticRole.DECORATIVE
        
        aria_label = img.get('aria-label', '')
        if aria_label and 'decorative' in aria_label.lower():
            return SemanticRole.DECORATIVE
        
        return SemanticRole.INFORMATIONAL
    
    def _determine_intent(self, img: Tag, image_type: ImageType, semantic_role: SemanticRole) -> ImageIntent:
        """Determine intent based on DOM context"""
        if image_type == ImageType.DECORATIVE_BACKGROUND:
            return ImageIntent.DECORATIVE
        
        if semantic_role == SemanticRole.DECORATIVE:
            return ImageIntent.DECORATIVE
        
        img_class = self._get_class_string(img)
        img_src = img.get('src', '')
        
        if self._matches_patterns(img_class, self.ICON_PATTERNS):
            return ImageIntent.DECORATIVE
        if self._matches_patterns(img_src.lower(), self.ICON_PATTERNS):
            return ImageIntent.DECORATIVE
        
        if self._matches_patterns(img_class, self.UI_ELEMENT_PATTERNS):
            return ImageIntent.DECORATIVE
        
        parent_context = self._get_parent_context(img)
        
        if self._matches_patterns(parent_context, self.DECORATIVE_PARENT_PATTERNS):
            return ImageIntent.DECORATIVE
        
        if self._matches_patterns(parent_context, self.CONTENT_PARENT_PATTERNS):
            return ImageIntent.CONTENT
        
        parent = img.parent
        if parent:
            if parent.name in ['figure', 'picture']:
                return ImageIntent.CONTENT
            if parent.name == 'a':
                href = parent.get('href', '')
                if href and not href.startswith('#') and not href.startswith('javascript:'):
                    return ImageIntent.CONTENT
        
        if self._is_in_semantic_content_element(img):
            return ImageIntent.CONTENT
        
        return ImageIntent.CONTENT
    
    def _determine_filename_type(self, img: Tag) -> FilenameType:
        """Determine if the filename is system-generated or descriptive"""
        src = img.get('src', '')
        if not src:
            return FilenameType.SYSTEM_GENERATED
        
        filename = src.split('/')[-1].split('?')[0]
        name_without_ext = filename.rsplit('.', 1)[0] if '.' in filename else filename
        
        for pattern in self.SYSTEM_FILENAME_PATTERNS:
            if re.match(pattern, name_without_ext, re.IGNORECASE):
                return FilenameType.SYSTEM_GENERATED
        
        if len(name_without_ext) < 3:
            return FilenameType.SYSTEM_GENERATED
        
        if name_without_ext.replace('-', '').replace('_', '').isdigit():
            return FilenameType.SYSTEM_GENERATED
        
        return FilenameType.DESCRIPTIVE
    
    def _calculate_seo_score(self, img: Tag, intent: ImageIntent, page_context: Optional[str] = None) -> int:
        """
        Calculate SEO relevance score for the image.
        
        Score components:
        +3 → content intent
        +2 → appears inside body content
        +1 → has caption or nearby descriptive text
        +3 → matches page service/product/location keywords
        +1 → has valid alt text
        """
        score = 0
        
        if intent == ImageIntent.CONTENT:
            score += 3
        
        if self._is_in_semantic_content_element(img):
            score += 2
        
        if self._has_nearby_caption(img):
            score += 1
        
        alt_text = img.get('alt', '')
        if alt_text and len(alt_text.strip()) > 3:
            score += 1
            if page_context:
                context_words = set(page_context.lower().split())
                alt_words = set(alt_text.lower().split())
                if context_words.intersection(alt_words):
                    score += 3
        
        return min(score, 10)
    
    def _get_class_string(self, element: Tag) -> str:
        """Get class attribute as a string"""
        classes = element.get('class', [])
        if isinstance(classes, list):
            return ' '.join(classes).lower()
        return str(classes).lower()
    
    def _get_parent_context(self, img: Tag) -> str:
        """Get combined class/id context from parent elements (up to 5 levels)"""
        context_parts = []
        parent = img.parent
        levels = 0
        
        while parent and levels < 5:
            if parent.name:
                context_parts.append(parent.name)
            
            parent_class = self._get_class_string(parent)
            if parent_class:
                context_parts.append(parent_class)
            
            parent_id = parent.get('id', '')
            if parent_id:
                context_parts.append(parent_id.lower())
            
            parent = parent.parent
            levels += 1
        
        return ' '.join(context_parts)
    
    def _matches_patterns(self, text: str, patterns: List[str]) -> bool:
        """Check if text contains any of the patterns"""
        text_lower = text.lower()
        return any(pattern in text_lower for pattern in patterns)
    
    def _is_in_semantic_content_element(self, img: Tag) -> bool:
        """Check if image is within a semantic content element"""
        content_elements = ['article', 'main', 'section', 'figure', 'aside']
        parent = img.parent
        levels = 0
        
        while parent and levels < 10:
            if parent.name in content_elements:
                parent_class = self._get_class_string(parent)
                parent_id = parent.get('id', '')
                
                if not self._matches_patterns(parent_class + ' ' + parent_id, self.DECORATIVE_PARENT_PATTERNS):
                    return True
            parent = parent.parent
            levels += 1
        
        return False
    
    def _has_nearby_caption(self, img: Tag) -> bool:
        """Check if image has a nearby caption or descriptive text"""
        parent = img.parent
        if parent and parent.name == 'figure':
            figcaption = parent.find('figcaption')
            if figcaption and figcaption.get_text().strip():
                return True
        
        next_sibling = img.find_next_sibling()
        if next_sibling:
            if next_sibling.name in ['figcaption', 'p', 'span', 'div']:
                sib_class = self._get_class_string(next_sibling)
                if 'caption' in sib_class or 'description' in sib_class:
                    return True
        
        return False
    
    def _generate_classification_reason(
        self,
        image_type: ImageType,
        intent: ImageIntent,
        semantic_role: SemanticRole,
        skip_alt_check: bool
    ) -> str:
        """Generate a human-readable explanation for the classification"""
        reasons = []
        
        if image_type == ImageType.DECORATIVE_BACKGROUND:
            reasons.append("CSS background image")
        
        if semantic_role == SemanticRole.DECORATIVE:
            reasons.append("marked as decorative (alt=\"\", role=presentation, or aria-hidden)")
        
        if intent == ImageIntent.DECORATIVE:
            if "background" not in ' '.join(reasons).lower():
                reasons.append("located in decorative context (hero/banner/UI element)")
        elif intent == ImageIntent.CONTENT:
            reasons.append("content image requiring alt text")
        
        if skip_alt_check:
            return f"Decorative image detected ({', '.join(reasons)}). ALT text and filename optimization are not required."
        else:
            return f"Content image detected ({', '.join(reasons)}). ALT text validation applies."


def classify_all_images(soup, page_context: Optional[str] = None) -> List[Dict]:
    """
    Classify all images on a page.
    
    Returns a list of dicts with image data and classification.
    """
    classifier = ImageClassifier()
    results = []
    
    images = soup.find_all('img')
    for img in images:
        classification = classifier.classify_image(img, page_context)
        
        results.append({
            'element': img,
            'src': img.get('src', ''),
            'alt': img.get('alt'),
            'classification': classification
        })
    
    return results
