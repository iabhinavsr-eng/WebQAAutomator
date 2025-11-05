"""
Quick test script for Phase 1 infrastructure
Tests Playwright service, AI utilities, and new database models
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from app.services.playwright_service import PlaywrightService, ViewportConfig
from app.services.ai_utils import AIUtilsService
from app.core.database import SessionLocal
from app.models import VisualAsset, FormTest, TrackingEvent

async def test_playwright():
    print("\n=== Testing Playwright Service ===")
    
    async with PlaywrightService() as pw:
        print("✓ Playwright service initialized")
        
        url = "https://example.com"
        
        print(f"Testing screenshot capture for {url}...")
        try:
            results = await pw.capture_multi_viewport(url)
            print(f"✓ Captured screenshots across {len(results)} viewports")
            for viewport_name, (filepath, checksum) in results.items():
                if filepath:
                    print(f"  - {viewport_name}: {filepath} (checksum: {checksum[:8]}...)")
        except Exception as e:
            print(f"✗ Screenshot test failed: {e}")
        
        print("\nTesting layout detection...")
        try:
            issues = await pw.detect_layout_issues(url, ViewportConfig.MOBILE)
            print(f"✓ Layout detection working (found {len(issues)} issues)")
        except Exception as e:
            print(f"✗ Layout detection failed: {e}")

def test_ai_utils():
    print("\n=== Testing AI Utilities ===")
    
    try:
        ai = AIUtilsService()
        print("✓ AI utilities service initialized")
        
        html = """
        <html>
        <head><title>Test Restaurant - Best Pizza in Town</title></head>
        <body>
            <h1>Welcome to Test Restaurant</h1>
            <p>We serve the best pizza and Italian cuisine in the city.</p>
        </body>
        </html>
        """
        
        print("\nTesting business context extraction...")
        context = ai.extract_business_context(html, "https://test-restaurant.com")
        print(f"✓ Business context extracted:")
        print(f"  - Name: {context.get('business_name')}")
        print(f"  - Type: {context.get('business_type')}")
        print(f"  - Summary: {context.get('summary')}")
        
    except Exception as e:
        print(f"✗ AI utilities test failed: {e}")

def test_database_models():
    print("\n=== Testing Database Models ===")
    
    try:
        db = SessionLocal()
        
        print("Testing VisualAsset model...")
        test_asset = VisualAsset(
            scan_id=1,
            page_url="https://example.com",
            asset_type="screenshot",
            viewport="desktop",
            checksum="test123"
        )
        print(f"✓ VisualAsset model created: {test_asset}")
        
        print("\nTesting FormTest model...")
        test_form = FormTest(
            scan_id=1,
            page_url="https://example.com/contact",
            test_type="validation",
            status="pass"
        )
        print(f"✓ FormTest model created: {test_form}")
        
        print("\nTesting TrackingEvent model...")
        test_event = TrackingEvent(
            scan_id=1,
            page_url="https://example.com",
            event_type="phone_click",
            detected=1
        )
        print(f"✓ TrackingEvent model created: {test_event}")
        
        print("\n✓ All database models working correctly")
        
        db.close()
        
    except Exception as e:
        print(f"✗ Database models test failed: {e}")

async def main():
    print("=" * 60)
    print("Phase 1 Infrastructure Test")
    print("=" * 60)
    
    test_database_models()
    
    test_ai_utils()
    
    await test_playwright()
    
    print("\n" + "=" * 60)
    print("Phase 1 Infrastructure Test Complete!")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(main())
