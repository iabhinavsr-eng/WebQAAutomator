import os
import base64
import asyncio
import httpx
from typing import Optional, Dict, List
import logging

logger = logging.getLogger(__name__)

class LambdaTestService:
    """Service for capturing Safari browser screenshots using LambdaTest API"""
    
    BASE_URL = "https://api.lambdatest.com/screenshots/v1"
    
    def __init__(self):
        self.username = os.environ.get('LT_USERNAME')
        self.access_key = os.environ.get('LT_ACCESS_KEY')
        self._auth_header = None
        
    @property
    def is_configured(self) -> bool:
        return bool(self.username and self.access_key)
    
    @property
    def auth_header(self) -> str:
        if not self._auth_header and self.is_configured:
            auth_string = f"{self.username}:{self.access_key}"
            auth_bytes = auth_string.encode('ascii')
            auth_base64 = base64.b64encode(auth_bytes).decode('ascii')
            self._auth_header = f"Basic {auth_base64}"
        return self._auth_header
    
    @property
    def headers(self) -> Dict[str, str]:
        return {
            "accept": "application/json",
            "Authorization": self.auth_header,
            "Content-Type": "application/json"
        }
    
    async def capture_safari_screenshot(self, url: str, timeout: int = 60) -> Optional[Dict]:
        """
        Capture a screenshot of the given URL on Safari browser.
        Returns screenshot info including the screenshot URL.
        """
        if not self.is_configured:
            logger.warning("LambdaTest not configured - missing credentials")
            return None
            
        try:
            payload = {
                "url": url,
                "defer_time": 5,
                "mac_res": "1920x1080",
                "smart_scroll": True,
                "configs": [
                    {
                        "platform": "macos ventura",
                        "browser": "safari",
                        "browser_version": "16.0",
                        "resolution": "1920x1080"
                    }
                ]
            }
            
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
                response = await client.post(
                    self.BASE_URL,
                    json=payload,
                    headers=self.headers
                )
                
                if response.status_code != 200:
                    logger.error(f"LambdaTest API error: {response.status_code} - {response.text}")
                    return None
                
                data = response.json()
                test_id = data.get('test_id')
                
                if not test_id:
                    logger.error("No test_id returned from LambdaTest")
                    return None
                
                logger.info(f"LambdaTest screenshot test started: {test_id}")
                
                screenshot_result = await self._poll_for_result(client, test_id, timeout=timeout)
                return screenshot_result
                
        except Exception as e:
            logger.error(f"LambdaTest screenshot capture failed: {e}")
            return None
    
    async def _poll_for_result(self, client: httpx.AsyncClient, test_id: str, timeout: int = 60) -> Optional[Dict]:
        """Poll for screenshot completion and return the result"""
        results_url = f"{self.BASE_URL}/{test_id}"
        start_time = asyncio.get_event_loop().time()
        
        while True:
            elapsed = asyncio.get_event_loop().time() - start_time
            if elapsed > timeout:
                logger.warning(f"LambdaTest screenshot timed out after {timeout}s")
                return None
            
            try:
                response = await client.get(results_url, headers=self.headers)
                
                if response.status_code == 200:
                    data = response.json()
                    status = data.get('test_status', '').lower()
                    
                    if status == 'completed':
                        screenshots = data.get('screenshots', [])
                        if screenshots:
                            screenshot = screenshots[0]
                            return {
                                'browser': 'Safari',
                                'platform': screenshot.get('os', 'macOS'),
                                'browser_version': screenshot.get('browser_version', '16.0'),
                                'screenshot_url': screenshot.get('screenshot_url'),
                                'status': 'success',
                                'resolution': '1920x1080'
                            }
                        return None
                    elif status in ['failed', 'error']:
                        logger.error(f"LambdaTest screenshot failed: {status}")
                        return None
                
            except Exception as e:
                logger.warning(f"Error polling LambdaTest: {e}")
            
            await asyncio.sleep(3)
    
    async def capture_multi_browser_screenshots(self, url: str, timeout: int = 90) -> List[Dict]:
        """
        Capture screenshots across multiple browsers including Safari.
        Returns list of screenshot results.
        """
        if not self.is_configured:
            logger.warning("LambdaTest not configured")
            return []
        
        try:
            payload = {
                "url": url,
                "defer_time": 5,
                "mac_res": "1920x1080",
                "win_res": "1920x1080",
                "smart_scroll": True,
                "configs": [
                    {
                        "platform": "macos ventura",
                        "browser": "safari",
                        "browser_version": "16.0",
                        "resolution": "1920x1080"
                    },
                    {
                        "platform": "macos ventura",
                        "browser": "chrome",
                        "browser_version": "120.0",
                        "resolution": "1920x1080"
                    },
                    {
                        "platform": "windows 11",
                        "browser": "edge",
                        "browser_version": "120.0",
                        "resolution": "1920x1080"
                    }
                ]
            }
            
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
                response = await client.post(
                    self.BASE_URL,
                    json=payload,
                    headers=self.headers
                )
                
                if response.status_code != 200:
                    logger.error(f"LambdaTest multi-browser error: {response.status_code}")
                    return []
                
                data = response.json()
                test_id = data.get('test_id')
                
                if not test_id:
                    return []
                
                logger.info(f"LambdaTest multi-browser test started: {test_id}")
                results = await self._poll_for_all_results(client, test_id, timeout=timeout)
                return results
                
        except Exception as e:
            logger.error(f"LambdaTest multi-browser failed: {e}")
            return []
    
    async def _poll_for_all_results(self, client: httpx.AsyncClient, test_id: str, timeout: int = 90) -> List[Dict]:
        """Poll for all screenshots completion"""
        results_url = f"{self.BASE_URL}/{test_id}"
        start_time = asyncio.get_event_loop().time()
        
        while True:
            elapsed = asyncio.get_event_loop().time() - start_time
            if elapsed > timeout:
                logger.warning(f"LambdaTest multi-browser timed out after {timeout}s")
                return []
            
            try:
                response = await client.get(results_url, headers=self.headers)
                
                if response.status_code == 200:
                    data = response.json()
                    status = data.get('test_status', '').lower()
                    
                    if status == 'completed':
                        screenshots = data.get('screenshots', [])
                        results = []
                        for ss in screenshots:
                            if ss.get('screenshot_url'):
                                results.append({
                                    'browser': ss.get('browser', 'Unknown').capitalize(),
                                    'platform': ss.get('os', 'Unknown'),
                                    'browser_version': ss.get('browser_version', ''),
                                    'screenshot_url': ss.get('screenshot_url'),
                                    'status': 'success',
                                    'resolution': ss.get('resolution', '1920x1080')
                                })
                        return results
                    elif status in ['failed', 'error']:
                        logger.error(f"LambdaTest multi-browser failed: {status}")
                        return []
                
            except Exception as e:
                logger.warning(f"Error polling LambdaTest: {e}")
            
            await asyncio.sleep(3)


lambdatest_service = LambdaTestService()
