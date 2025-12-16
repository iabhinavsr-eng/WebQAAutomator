"""
Unit tests for ImageClassifier service.

Tests cover:
- Decorative background images
- Hero/banner UI images
- Content images missing ALT
- Content images with system-generated filenames
- Semantic role detection (alt="", role=presentation, aria-hidden)
- SEO score calculation
"""

import pytest
from bs4 import BeautifulSoup
from app.services.image_classifier import (
    ImageClassifier, ImageType, ImageIntent, SemanticRole, FilenameType,
    classify_all_images
)


class TestImageClassifier:
    """Test suite for ImageClassifier"""
    
    @pytest.fixture
    def classifier(self):
        return ImageClassifier()
    
    def _create_img(self, html: str) -> BeautifulSoup:
        """Helper to create a soup with an img element"""
        soup = BeautifulSoup(html, 'html.parser')
        return soup.find('img')
    
    def test_decorative_empty_alt(self, classifier):
        """Test: Image with alt='' is classified as decorative"""
        img = self._create_img('<img src="test.jpg" alt="">')
        result = classifier.classify_image(img)
        
        assert result.semantic_role == SemanticRole.DECORATIVE
        assert result.skip_alt_check is True
        assert "decorative" in result.classification_reason.lower()
    
    def test_decorative_role_presentation(self, classifier):
        """Test: Image with role=presentation is decorative"""
        img = self._create_img('<img src="icon.png" role="presentation">')
        result = classifier.classify_image(img)
        
        assert result.semantic_role == SemanticRole.DECORATIVE
        assert result.skip_alt_check is True
    
    def test_decorative_aria_hidden(self, classifier):
        """Test: Image with aria-hidden=true is decorative"""
        img = self._create_img('<img src="bg.jpg" aria-hidden="true">')
        result = classifier.classify_image(img)
        
        assert result.semantic_role == SemanticRole.DECORATIVE
        assert result.skip_alt_check is True
    
    def test_hero_banner_image(self, classifier):
        """Test: Image in hero section is decorative"""
        html = '''
        <section class="hero-banner">
            <img src="hero-bg.jpg" alt="Hero background">
        </section>
        '''
        soup = BeautifulSoup(html, 'html.parser')
        img = soup.find('img')
        result = classifier.classify_image(img)
        
        assert result.intent == ImageIntent.DECORATIVE
        assert result.skip_alt_check is True
    
    def test_slider_carousel_image(self, classifier):
        """Test: Image in slider/carousel is decorative"""
        html = '''
        <div class="slider-wrapper carousel">
            <img src="slide1.jpg">
        </div>
        '''
        soup = BeautifulSoup(html, 'html.parser')
        img = soup.find('img')
        result = classifier.classify_image(img)
        
        assert result.intent == ImageIntent.DECORATIVE
    
    def test_content_image_in_article(self, classifier):
        """Test: Image in article body is content"""
        html = '''
        <article class="blog-post">
            <p>Some text here</p>
            <img src="product.jpg" alt="Product image">
        </article>
        '''
        soup = BeautifulSoup(html, 'html.parser')
        img = soup.find('img')
        result = classifier.classify_image(img)
        
        assert result.intent == ImageIntent.CONTENT
        assert result.skip_alt_check is False
    
    def test_content_image_in_service_section(self, classifier):
        """Test: Image in service section is content"""
        html = '''
        <section class="service-description">
            <img src="service.jpg" alt="Our service">
        </section>
        '''
        soup = BeautifulSoup(html, 'html.parser')
        img = soup.find('img')
        result = classifier.classify_image(img)
        
        assert result.intent == ImageIntent.CONTENT
    
    def test_content_image_missing_alt(self, classifier):
        """Test: Content image without alt should NOT skip alt check"""
        html = '''
        <article class="blog-content">
            <img src="important.jpg">
        </article>
        '''
        soup = BeautifulSoup(html, 'html.parser')
        img = soup.find('img')
        result = classifier.classify_image(img)
        
        assert result.intent == ImageIntent.CONTENT
        assert result.skip_alt_check is False
    
    def test_icon_class_is_decorative(self, classifier):
        """Test: Image with icon class is decorative"""
        img = self._create_img('<img src="menu-icon.svg" class="nav-icon">')
        result = classifier.classify_image(img)
        
        assert result.intent == ImageIntent.DECORATIVE
    
    def test_font_awesome_icon_is_decorative(self, classifier):
        """Test: Font Awesome icon is decorative"""
        img = self._create_img('<img src="icon.svg" class="fas fa-home">')
        result = classifier.classify_image(img)
        
        assert result.intent == ImageIntent.DECORATIVE
    
    def test_system_generated_filename_numeric(self, classifier):
        """Test: Numeric filename is system-generated"""
        img = self._create_img('<img src="/uploads/12345678.jpg">')
        result = classifier.classify_image(img)
        
        assert result.filename_type == FilenameType.SYSTEM_GENERATED
    
    def test_system_generated_filename_hash(self, classifier):
        """Test: Hash-based filename is system-generated"""
        img = self._create_img('<img src="/images/a1b2c3d4e5f6.png">')
        result = classifier.classify_image(img)
        
        assert result.filename_type == FilenameType.SYSTEM_GENERATED
    
    def test_system_generated_filename_uuid(self, classifier):
        """Test: UUID filename is system-generated"""
        img = self._create_img('<img src="/media/550e8400-e29b-41d4-a716-446655440000.jpg">')
        result = classifier.classify_image(img)
        
        assert result.filename_type == FilenameType.SYSTEM_GENERATED
    
    def test_system_generated_filename_wp_image(self, classifier):
        """Test: WordPress image filename is system-generated"""
        img = self._create_img('<img src="/wp-content/uploads/wp-image-1234.jpg">')
        result = classifier.classify_image(img)
        
        assert result.filename_type == FilenameType.SYSTEM_GENERATED
    
    def test_descriptive_filename(self, classifier):
        """Test: Descriptive filename is identified correctly"""
        img = self._create_img('<img src="/images/team-photo-office.jpg">')
        result = classifier.classify_image(img)
        
        assert result.filename_type == FilenameType.DESCRIPTIVE
    
    def test_figure_with_image_is_content(self, classifier):
        """Test: Image in figure element is content"""
        html = '''
        <figure>
            <img src="chart.png" alt="Sales chart">
            <figcaption>Q4 Sales Report</figcaption>
        </figure>
        '''
        soup = BeautifulSoup(html, 'html.parser')
        img = soup.find('img')
        result = classifier.classify_image(img)
        
        assert result.intent == ImageIntent.CONTENT
        assert result.seo_score > 0
    
    def test_seo_score_high_for_content_with_caption(self, classifier):
        """Test: SEO score is higher for content images with captions"""
        html = '''
        <article class="main-content">
            <figure>
                <img src="product.jpg" alt="Premium product for home improvement">
                <figcaption>Our flagship product</figcaption>
            </figure>
        </article>
        '''
        soup = BeautifulSoup(html, 'html.parser')
        img = soup.find('img')
        result = classifier.classify_image(img, "home improvement products")
        
        assert result.seo_score >= 5
        assert result.skip_filename_check is False
    
    def test_seo_score_low_for_decorative(self, classifier):
        """Test: SEO score is low for decorative images"""
        html = '''
        <div class="hero-background parallax">
            <img src="bg-pattern.png" alt="">
        </div>
        '''
        soup = BeautifulSoup(html, 'html.parser')
        img = soup.find('img')
        result = classifier.classify_image(img)
        
        assert result.seo_score < 5
        assert result.skip_filename_check is True
    
    def test_ui_mockup_is_decorative(self, classifier):
        """Test: UI mockup/animation container is decorative"""
        html = '''
        <div class="mockup-container animation-wrapper">
            <img src="phone-mockup.png">
        </div>
        '''
        soup = BeautifulSoup(html, 'html.parser')
        img = soup.find('img')
        result = classifier.classify_image(img)
        
        assert result.intent == ImageIntent.DECORATIVE
    
    def test_loader_spinner_is_decorative(self, classifier):
        """Test: Loader/spinner image is decorative"""
        html = '<img src="loading.gif" class="spinner preloader">'
        soup = BeautifulSoup(html, 'html.parser')
        img = soup.find('img')
        result = classifier.classify_image(img)
        
        assert result.intent == ImageIntent.DECORATIVE


class TestClassifyAllImages:
    """Test the classify_all_images helper function"""
    
    def test_classify_multiple_images(self):
        """Test classifying all images on a page"""
        html = '''
        <html>
        <body>
            <header class="hero-banner">
                <img src="hero.jpg" alt="">
            </header>
            <article class="blog-content">
                <img src="article-img.jpg" alt="Article illustration">
            </article>
            <footer>
                <img src="logo.svg" role="presentation">
            </footer>
        </body>
        </html>
        '''
        soup = BeautifulSoup(html, 'html.parser')
        results = classify_all_images(soup)
        
        assert len(results) == 3
        
        hero_img = next(r for r in results if 'hero' in r['src'])
        assert hero_img['classification'].intent == ImageIntent.DECORATIVE
        
        article_img = next(r for r in results if 'article' in r['src'])
        assert article_img['classification'].intent == ImageIntent.CONTENT
        
        logo_img = next(r for r in results if 'logo' in r['src'])
        assert logo_img['classification'].semantic_role == SemanticRole.DECORATIVE


class TestFalsePositiveReduction:
    """Tests specifically validating false positive reduction"""
    
    @pytest.fixture
    def classifier(self):
        return ImageClassifier()
    
    def test_no_false_positive_for_empty_alt_decorative(self, classifier):
        """Verify no error for decorative image with empty alt"""
        html = '''
        <div class="background-wrapper">
            <img src="texture.png" alt="" role="presentation">
        </div>
        '''
        soup = BeautifulSoup(html, 'html.parser')
        img = soup.find('img')
        result = classifier.classify_image(img)
        
        assert result.skip_alt_check is True
        assert "not required" in result.classification_reason.lower() or "decorative" in result.classification_reason.lower()
    
    def test_no_false_positive_for_hero_banner(self, classifier):
        """Verify no ALT text error for hero/banner images"""
        html = '''
        <section id="hero" class="banner-section">
            <img src="banner.jpg">
        </section>
        '''
        soup = BeautifulSoup(html, 'html.parser')
        img = soup.find('img')
        result = classifier.classify_image(img)
        
        assert result.skip_alt_check is True
    
    def test_true_positive_for_content_image_no_alt(self, classifier):
        """Verify ALT text error IS raised for content image without alt"""
        html = '''
        <article class="service-details main-content">
            <h2>Our Services</h2>
            <img src="service-photo.jpg">
        </article>
        '''
        soup = BeautifulSoup(html, 'html.parser')
        img = soup.find('img')
        result = classifier.classify_image(img)
        
        assert result.skip_alt_check is False
        assert result.intent == ImageIntent.CONTENT
    
    def test_no_filename_warning_for_decorative(self, classifier):
        """Verify no filename SEO warning for decorative images"""
        html = '''
        <div class="hero-overlay">
            <img src="12345.png" alt="">
        </div>
        '''
        soup = BeautifulSoup(html, 'html.parser')
        img = soup.find('img')
        result = classifier.classify_image(img)
        
        assert result.skip_filename_check is True
    
    def test_filename_warning_for_content_with_system_name(self, classifier):
        """Verify filename warning for content image with system-generated name"""
        html = '''
        <article class="portfolio-item">
            <img src="img_20231215_123456.jpg" alt="Our latest project">
        </article>
        '''
        soup = BeautifulSoup(html, 'html.parser')
        img = soup.find('img')
        result = classifier.classify_image(img)
        
        assert result.intent == ImageIntent.CONTENT
        assert result.filename_type == FilenameType.SYSTEM_GENERATED
        assert result.skip_filename_check is False


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
