import asyncio
import logging
import os
from typing import List, Dict, Optional
from pathlib import Path
from datetime import datetime
import hashlib

from .playwright_service import PlaywrightService, ViewportConfig
from .lambdatest_service import lambdatest_service

logger = logging.getLogger(__name__)

SCREENSHOTS_DIR = Path("/home/runner/workspace/backend/screenshots")
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
logger.info(f"Screenshots directory: {SCREENSHOTS_DIR}")

async def capture_all_screenshots(url: str, timeout: int = 45) -> List[Dict]:
    """
    Capture screenshots from multiple sources:
    1. Playwright (Desktop, Tablet, Mobile viewports)
    2. LambdaTest (Safari on macOS) - if credentials available
    
    Returns list of screenshot records ready for VisualAsset insertion.
    """
    screenshots = []
    
    playwright_task = capture_playwright_screenshots(url, timeout=30)
    lambdatest_task = capture_lambdatest_safari(url, timeout=45)
    
    results = await asyncio.gather(
        playwright_task,
        lambdatest_task,
        return_exceptions=True
    )
    
    if isinstance(results[0], list):
        screenshots.extend(results[0])
    elif isinstance(results[0], Exception):
        logger.error(f"Playwright screenshots failed: {results[0]}")
    
    if isinstance(results[1], list):
        screenshots.extend(results[1])
    elif isinstance(results[1], Exception):
        logger.error(f"LambdaTest screenshots failed: {results[1]}")
    
    return screenshots


async def capture_playwright_screenshots(url: str, timeout: int = 30) -> List[Dict]:
    """Capture screenshots using Playwright for different viewports"""
    screenshots = []
    
    viewports = [
        {"width": 1920, "height": 1080, "name": "Desktop (1920x1080)"},
        {"width": 768, "height": 1024, "name": "Tablet (768x1024)"},
        {"width": 375, "height": 667, "name": "Mobile (375x667)"},
    ]
    
    try:
        async with PlaywrightService() as pw:
            for viewport in viewports:
                try:
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    url_hash = hashlib.md5(url.encode()).hexdigest()[:8]
                    safe_name = viewport['name'].replace(' ', '_').replace('(', '').replace(')', '')
                    filename = f"{safe_name}_{url_hash}_{timestamp}.png"
                    filepath = SCREENSHOTS_DIR / filename
                    
                    page = await pw.browser.new_page(
                        viewport={"width": viewport["width"], "height": viewport["height"]}
                    )
                    
                    try:
                        await asyncio.wait_for(
                            page.goto(url, wait_until="networkidle"),
                            timeout=15
                        )
                    except asyncio.TimeoutError:
                        await page.goto(url, wait_until="domcontentloaded", timeout=10)
                    
                    await page.screenshot(path=str(filepath), full_page=False)
                    await page.close()
                    
                    screenshot_url = f"/screenshots/{filename}"
                    
                    screenshots.append({
                        'page_url': url,
                        'asset_type': 'resolution_screenshot',
                        'viewport': viewport['name'],
                        'browser': 'Chromium',
                        'platform': 'Linux',
                        'file_path': screenshot_url,
                        'source': 'playwright'
                    })
                    
                    logger.info(f"Captured {viewport['name']} screenshot: {filename}")
                    
                except Exception as e:
                    logger.error(f"Failed to capture {viewport['name']}: {e}")
                    
    except Exception as e:
        logger.error(f"Playwright screenshot capture failed: {e}")
    
    return screenshots


async def capture_lambdatest_safari(url: str, timeout: int = 45) -> List[Dict]:
    """Capture Safari screenshot using LambdaTest API"""
    screenshots = []
    
    if not lambdatest_service.is_configured:
        logger.info("LambdaTest not configured - skipping Safari screenshot")
        return screenshots
    
    try:
        result = await asyncio.wait_for(
            lambdatest_service.capture_safari_screenshot(url, timeout=timeout),
            timeout=timeout + 5
        )
        
        if result and result.get('screenshot_url'):
            screenshots.append({
                'page_url': url,
                'asset_type': 'browser_screenshot',
                'viewport': result.get('resolution', '1920x1080'),
                'browser': 'Safari',
                'platform': result.get('platform', 'macOS Ventura'),
                'file_path': result.get('screenshot_url'),
                'source': 'lambdatest'
            })
            logger.info(f"Captured Safari screenshot via LambdaTest")
        else:
            logger.warning("LambdaTest Safari screenshot returned no result")
            
    except asyncio.TimeoutError:
        logger.warning(f"LambdaTest Safari screenshot timed out after {timeout}s")
    except Exception as e:
        logger.error(f"LambdaTest Safari screenshot failed: {e}")
    
    return screenshots
