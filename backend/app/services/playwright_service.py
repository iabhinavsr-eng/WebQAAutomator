import asyncio
import hashlib
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from playwright.async_api import async_playwright, Browser, Page, ViewportSize
import logging

logger = logging.getLogger(__name__)

class ViewportConfig:
    DESKTOP = {"width": 1920, "height": 1080, "name": "desktop"}
    TABLET = {"width": 768, "height": 1024, "name": "tablet"}
    MOBILE = {"width": 375, "height": 667, "name": "mobile"}
    
    @classmethod
    def all(cls) -> List[Dict]:
        return [cls.DESKTOP, cls.TABLET, cls.MOBILE]

class PlaywrightService:
    def __init__(self):
        self.browser: Optional[Browser] = None
        self.screenshots_dir = Path("screenshots")
        self.screenshots_dir.mkdir(exist_ok=True)
        
    async def __aenter__(self):
        self.playwright = await async_playwright().start()
        
        # Find system Chromium installed via Nix
        chromium_path = shutil.which('chromium') or shutil.which('chromium-browser')
        
        if chromium_path:
            logger.info(f"Using system Chromium at: {chromium_path}")
            self.browser = await self.playwright.chromium.launch(
                executable_path=chromium_path,
                headless=True,
                args=[
                    '--no-sandbox',
                    '--disable-setuid-sandbox',
                    '--disable-dev-shm-usage',
                    '--disable-gpu',
                    '--disable-software-rasterizer'
                ]
            )
        else:
            logger.warning("System Chromium not found, using Playwright's bundled browser")
            self.browser = await self.playwright.chromium.launch(
                headless=True,
                args=[
                    '--no-sandbox',
                    '--disable-setuid-sandbox',
                    '--disable-dev-shm-usage',
                    '--disable-gpu'
                ]
            )
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.browser:
            await self.browser.close()
        if hasattr(self, 'playwright'):
            await self.playwright.stop()
    
    async def capture_screenshot(
        self, 
        url: str, 
        viewport: Dict, 
        selector: Optional[str] = None,
        full_page: bool = False
    ) -> Tuple[str, str]:
        if not self.browser:
            raise RuntimeError("Browser not initialized. Use async context manager.")
        
        page = await self.browser.new_page(
            viewport=ViewportSize(width=viewport["width"], height=viewport["height"])
        )
        
        try:
            await page.goto(url, wait_until="networkidle", timeout=30000)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            url_hash = hashlib.md5(url.encode()).hexdigest()[:8]
            filename = f"{viewport['name']}_{url_hash}_{timestamp}.png"
            filepath = self.screenshots_dir / filename
            
            if selector:
                element = await page.query_selector(selector)
                if element:
                    await element.screenshot(path=str(filepath))
                else:
                    logger.warning(f"Selector {selector} not found on {url}")
                    await page.screenshot(path=str(filepath), full_page=full_page)
            else:
                await page.screenshot(path=str(filepath), full_page=full_page)
            
            checksum = hashlib.md5(filepath.read_bytes()).hexdigest()
            
            return str(filepath), checksum
            
        except Exception as e:
            logger.error(f"Screenshot failed for {url} at {viewport['name']}: {e}")
            raise
        finally:
            await page.close()
    
    async def capture_multi_viewport(
        self, 
        url: str, 
        viewports: Optional[List[Dict]] = None,
        selector: Optional[str] = None
    ) -> Dict[str, Tuple[str, str]]:
        if viewports is None:
            viewports = ViewportConfig.all()
        
        results = {}
        for viewport in viewports:
            try:
                filepath, checksum = await self.capture_screenshot(
                    url, viewport, selector, full_page=False
                )
                results[viewport['name']] = (filepath, checksum)
            except Exception as e:
                logger.error(f"Failed to capture {viewport['name']} for {url}: {e}")
                results[viewport['name']] = (None, None)
        
        return results
    
    async def get_page_metrics(self, url: str, viewport: Dict) -> Dict:
        if not self.browser:
            raise RuntimeError("Browser not initialized. Use async context manager.")
        
        page = await self.browser.new_page(
            viewport=ViewportSize(width=viewport["width"], height=viewport["height"])
        )
        
        try:
            await page.goto(url, wait_until="networkidle", timeout=30000)
            
            metrics = await page.evaluate('''() => {
                return {
                    scrollHeight: document.documentElement.scrollHeight,
                    scrollWidth: document.documentElement.scrollWidth,
                    clientHeight: document.documentElement.clientHeight,
                    clientWidth: document.documentElement.clientWidth,
                    hasOverflow: document.documentElement.scrollHeight > window.innerHeight
                }
            }''')
            
            return metrics
            
        except Exception as e:
            logger.error(f"Failed to get metrics for {url}: {e}")
            return {}
        finally:
            await page.close()
    
    async def detect_layout_issues(self, url: str, viewport: Dict) -> List[Dict]:
        if not self.browser:
            raise RuntimeError("Browser not initialized. Use async context manager.")
        
        page = await self.browser.new_page(
            viewport=ViewportSize(width=viewport["width"], height=viewport["height"])
        )
        
        issues = []
        
        try:
            await page.goto(url, wait_until="networkidle", timeout=30000)
            
            layout_checks = await page.evaluate('''() => {
                const issues = [];
                
                const elements = document.querySelectorAll('*');
                elements.forEach(el => {
                    const rect = el.getBoundingClientRect();
                    const styles = window.getComputedStyle(el);
                    
                    if (rect.width > window.innerWidth) {
                        issues.push({
                            type: 'horizontal_overflow',
                            selector: el.tagName.toLowerCase() + (el.className ? '.' + el.className.split(' ')[0] : ''),
                            width: rect.width,
                            viewport: window.innerWidth
                        });
                    }
                    
                    if (el.scrollWidth > el.clientWidth && styles.overflow === 'visible') {
                        issues.push({
                            type: 'content_overflow',
                            selector: el.tagName.toLowerCase() + (el.id ? '#' + el.id : ''),
                            scrollWidth: el.scrollWidth,
                            clientWidth: el.clientWidth
                        });
                    }
                });
                
                return issues;
            }''')
            
            return layout_checks
            
        except Exception as e:
            logger.error(f"Failed to detect layout issues for {url}: {e}")
            return []
        finally:
            await page.close()
    
    async def submit_form(
        self, 
        url: str, 
        form_data: Dict[str, str],
        form_selector: Optional[str] = None
    ) -> Dict:
        if not self.browser:
            raise RuntimeError("Browser not initialized. Use async context manager.")
        
        page = await self.browser.new_page()
        
        try:
            await page.goto(url, wait_until="networkidle", timeout=30000)
            
            if form_selector:
                form = await page.query_selector(form_selector)
                if not form:
                    return {"success": False, "error": "Form not found"}
            
            for field_name, value in form_data.items():
                try:
                    await page.fill(f'input[name="{field_name}"], textarea[name="{field_name}"]', value)
                except Exception as e:
                    logger.warning(f"Could not fill field {field_name}: {e}")
            
            submit_button = await page.query_selector('button[type="submit"], input[type="submit"]')
            if submit_button:
                await submit_button.click()
                await page.wait_for_load_state("networkidle", timeout=10000)
                
                final_url = page.url
                content = await page.content()
                
                return {
                    "success": True,
                    "final_url": final_url,
                    "content_length": len(content),
                    "redirected": final_url != url
                }
            else:
                return {"success": False, "error": "Submit button not found"}
                
        except Exception as e:
            logger.error(f"Form submission failed for {url}: {e}")
            return {"success": False, "error": str(e)}
        finally:
            await page.close()
    
    async def check_google_tag_events(self, url: str) -> Dict[str, bool]:
        if not self.browser:
            raise RuntimeError("Browser not initialized. Use async context manager.")
        
        page = await self.browser.new_page()
        
        try:
            data_layer_events = []
            
            await page.expose_function('captureDataLayer', lambda event: data_layer_events.append(event))
            
            await page.goto(url, wait_until="networkidle", timeout=30000)
            
            await page.evaluate('''() => {
                if (window.dataLayer) {
                    const originalPush = window.dataLayer.push;
                    window.dataLayer.push = function() {
                        const result = originalPush.apply(this, arguments);
                        if (arguments[0] && arguments[0].event) {
                            window.captureDataLayer(arguments[0]);
                        }
                        return result;
                    };
                }
            }''')
            
            phone_link = await page.query_selector('a[href^="tel:"]')
            if phone_link:
                await phone_link.click()
                await asyncio.sleep(0.5)
            
            email_link = await page.query_selector('a[href^="mailto:"]')
            if email_link:
                await email_link.click()
                await asyncio.sleep(0.5)
            
            form_submit = await page.query_selector('button[type="submit"]')
            if form_submit:
                await form_submit.click()
                await asyncio.sleep(0.5)
            
            events_detected = {
                "phone_click": any(e.get("event") == "phone_click" for e in data_layer_events),
                "email_click": any(e.get("event") == "email_click" for e in data_layer_events),
                "form_submit": any(e.get("event") in ["form_submit", "form_submission"] for e in data_layer_events)
            }
            
            return events_detected
            
        except Exception as e:
            logger.error(f"Google Tag event check failed for {url}: {e}")
            return {"phone_click": False, "email_click": False, "form_submit": False}
        finally:
            await page.close()
