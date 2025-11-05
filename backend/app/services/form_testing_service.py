import asyncio
import logging
import re
from typing import Dict, List, Optional
from bs4 import BeautifulSoup

from backend.app.services.playwright_service import PlaywrightService

logger = logging.getLogger(__name__)

class FormTestingService:
    def __init__(self):
        self.test_email = "qa-test@example.com"
        self.test_phone = "555-123-4567"
        self.test_name = "QA Test User"
        self.test_message = "This is an automated QA test message."
    
    async def _select_valid_option(self, page, select_selector: str):
        """
        Select first non-empty, non-disabled option from dropdown
        """
        try:
            # Get all options and find first valid one
            options = await page.evaluate(f'''() => {{
                const select = document.querySelector('{select_selector}');
                if (!select) return [];
                return Array.from(select.options).map((opt, idx) => ({{
                    index: idx,
                    value: opt.value,
                    disabled: opt.disabled
                }}));
            }}''')
            
            # Find first non-empty, non-disabled option
            for opt in options:
                if opt['value'] and not opt['disabled']:
                    await page.select_option(select_selector, index=opt['index'])
                    return True
            
            # Fallback to index 1 if available (skip first placeholder)
            if len(options) > 1:
                await page.select_option(select_selector, index=1)
                return True
                
        except Exception as e:
            logger.debug(f"Could not select option: {e}")
        
        return False
        
    async def run_form_tests(self, url: str, page_html: str) -> Dict[str, List[Dict]]:
        """
        Run comprehensive form tests on a page
        
        Returns:
        {
            'validation_issues': [...],
            'submission_results': [...],
            'email_notification_issues': [...]
        }
        """
        results = {
            'validation_issues': [],
            'submission_results': [],
            'email_notification_issues': []
        }
        
        # Parse HTML to find forms
        forms = self._detect_forms(page_html)
        
        if not forms:
            return results
        
        # Test each form with Playwright
        async with PlaywrightService() as pw:
            for form_info in forms[:3]:  # Test up to 3 forms per page
                try:
                    # Test required field validation
                    validation_issues = await self._test_field_validation(
                        pw, url, form_info
                    )
                    results['validation_issues'].extend(validation_issues)
                    
                    # Test form submission
                    submission_result = await self._test_form_submission(
                        pw, url, form_info
                    )
                    if submission_result:
                        results['submission_results'].append(submission_result)
                        
                        # Check for email notification triggers
                        email_issues = self._check_email_notifications(
                            submission_result, url
                        )
                        results['email_notification_issues'].extend(email_issues)
                        
                except Exception as e:
                    logger.error(f"Form test failed for {url}: {e}")
        
        return results
    
    def _detect_forms(self, html: str) -> List[Dict]:
        """
        Detect forms in HTML and extract their structure
        
        Returns list of form info dicts
        """
        soup = BeautifulSoup(html, 'html.parser')
        forms = soup.find_all('form')
        
        form_list = []
        for idx, form in enumerate(forms):
            form_info = {
                'index': idx,
                'id': form.get('id', f'form-{idx}'),
                'action': form.get('action', ''),
                'method': form.get('method', 'post').lower(),
                'fields': []
            }
            
            # Find all input fields
            inputs = form.find_all(['input', 'textarea', 'select'])
            for input_elem in inputs:
                field_type = input_elem.get('type', 'text').lower()
                
                # Skip hidden fields and buttons
                if field_type in ['hidden', 'submit', 'button']:
                    continue
                
                field_info = {
                    'name': input_elem.get('name', ''),
                    'type': field_type,
                    'required': input_elem.has_attr('required'),
                    'placeholder': input_elem.get('placeholder', ''),
                    'pattern': input_elem.get('pattern', ''),
                    'tag': input_elem.name
                }
                
                if field_info['name']:  # Only include fields with names
                    form_info['fields'].append(field_info)
            
            # Check for submit button
            submit_button = form.find(['button', 'input'], type='submit')
            form_info['has_submit'] = submit_button is not None
            
            if form_info['fields']:  # Only include forms with fields
                form_list.append(form_info)
        
        return form_list
    
    async def _test_field_validation(
        self, 
        pw: PlaywrightService, 
        url: str, 
        form_info: Dict
    ) -> List[Dict]:
        """
        Test required field validation and email format validation
        """
        issues = []
        
        try:
            page = await pw.browser.new_page()
            await page.goto(url, wait_until="networkidle", timeout=30000)
            
            # Build form-specific selector
            form_selector = f'form#{form_info["id"]}' if form_info['id'] != f'form-{form_info["index"]}' else f'form:nth-of-type({form_info["index"] + 1})'
            
            # Find submit button within this specific form
            submit_button = await page.query_selector(f'{form_selector} button[type="submit"], {form_selector} input[type="submit"]')
            
            if submit_button:
                # Test 1: Try to submit empty form
                for field in form_info['fields']:
                    if field['name']:
                        try:
                            field_selector = f'{form_selector} input[name="{field["name"]}"], {form_selector} textarea[name="{field["name"]}"]'
                            await page.fill(field_selector, '')
                        except:
                            pass
                
                await submit_button.click()
                await asyncio.sleep(1)
                
                current_url = page.url
                page_content = await page.content()
                
                required_fields = [f for f in form_info['fields'] if f['required']]
                if required_fields and (current_url != url or 'success' in page_content.lower() or 'thank' in page_content.lower()):
                    issues.append({
                        'page_url': url,
                        'form_id': form_info['id'],
                        'issue_type': 'missing_required_validation',
                        'details': f"Form submitted without filling {len(required_fields)} required field(s)",
                        'severity': 'high'
                    })
                
                # Test 2: Email field validation
                # Reload page for fresh form state
                await page.goto(url, wait_until="networkidle", timeout=30000)
                
                email_fields = [f for f in form_info['fields'] if f['type'] == 'email']
                for email_field in email_fields:
                    try:
                        # Fill ALL other required fields with valid data first
                        for field in form_info['fields']:
                            if field['name'] and field['name'] != email_field['name']:
                                try:
                                    if field['type'] == 'file':
                                        # Skip file inputs - cannot automate without actual files
                                        continue
                                    elif field['tag'] == 'select':
                                        # Select first valid (non-empty) option
                                        select_selector = f'{form_selector} select[name="{field["name"]}"]'
                                        await self._select_valid_option(page, select_selector)
                                    elif field['type'] in ['checkbox', 'radio']:
                                        # Check first option
                                        check_selector = f'{form_selector} input[name="{field["name"]}"]'
                                        await page.check(check_selector)
                                    elif field['type'] == 'tel':
                                        field_selector = f'{form_selector} input[name="{field["name"]}"]'
                                        await page.fill(field_selector, self.test_phone)
                                    elif field['tag'] == 'textarea':
                                        field_selector = f'{form_selector} textarea[name="{field["name"]}"]'
                                        await page.fill(field_selector, self.test_message)
                                    else:
                                        field_selector = f'{form_selector} input[name="{field["name"]}"]'
                                        await page.fill(field_selector, "Test Data")
                                except:
                                    pass
                        
                        # Now fill email field with INVALID email
                        email_selector = f'{form_selector} input[name="{email_field["name"]}"]'
                        await page.fill(email_selector, 'invalid-email')
                        
                        # Try to submit
                        submit_btn = await page.query_selector(f'{form_selector} button[type="submit"], {form_selector} input[type="submit"]')
                        if submit_btn:
                            await submit_btn.click()
                            await asyncio.sleep(0.5)
                            
                            # Check if validation fired
                            validation_message = await page.evaluate(f'''() => {{
                                const field = document.querySelector('{email_selector}');
                                return field ? field.validationMessage : '';
                            }}''')
                            
                            if not validation_message:
                                issues.append({
                                    'page_url': url,
                                    'form_id': form_info['id'],
                                    'issue_type': 'missing_email_validation',
                                    'field': email_field['name'],
                                    'details': f"Email field '{email_field['name']}' accepts invalid email format",
                                    'severity': 'medium'
                                })
                    except Exception as e:
                        logger.error(f"Email validation test failed: {e}")
            
            await page.close()
            
        except Exception as e:
            logger.error(f"Field validation test failed for {url}: {e}")
        
        return issues
    
    async def _test_form_submission(
        self, 
        pw: PlaywrightService, 
        url: str, 
        form_info: Dict
    ) -> Optional[Dict]:
        """
        Submit form with test data and capture result
        """
        try:
            page = await pw.browser.new_page()
            await page.goto(url, wait_until="networkidle", timeout=30000)
            
            # Build form-specific selector
            form_selector = f'form#{form_info["id"]}' if form_info['id'] != f'form-{form_info["index"]}' else f'form:nth-of-type({form_info["index"] + 1})'
            
            # Fill form with test data
            for field in form_info['fields']:
                field_name = field['name']
                field_type = field['type']
                field_tag = field['tag']
                
                try:
                    # Handle different field types
                    if field_type == 'file':
                        # Skip file inputs - cannot automate without actual files
                        logger.debug(f"Skipping file input: {field_name}")
                        continue
                    elif field_tag == 'select':
                        # Select first valid (non-empty) option
                        select_selector = f'{form_selector} select[name="{field_name}"]'
                        await self._select_valid_option(page, select_selector)
                    elif field_type in ['checkbox', 'radio']:
                        # Check first option
                        check_selector = f'{form_selector} input[name="{field_name}"]'
                        await page.check(check_selector)
                    elif field_type == 'email':
                        field_selector = f'{form_selector} input[name="{field_name}"]'
                        await page.fill(field_selector, self.test_email)
                    elif field_type == 'tel':
                        field_selector = f'{form_selector} input[name="{field_name}"]'
                        await page.fill(field_selector, self.test_phone)
                    elif field_type in ['text', 'search']:
                        # Try to infer field purpose from name/placeholder
                        field_lower = f"{field_name} {field.get('placeholder', '')}".lower()
                        if 'name' in field_lower and 'email' not in field_lower:
                            value = self.test_name
                        elif 'phone' in field_lower:
                            value = self.test_phone
                        elif 'email' in field_lower:
                            value = self.test_email
                        else:
                            value = "Test input"
                        field_selector = f'{form_selector} input[name="{field_name}"]'
                        await page.fill(field_selector, value)
                    elif field_type == 'number':
                        field_selector = f'{form_selector} input[name="{field_name}"]'
                        await page.fill(field_selector, "12345")
                    elif field_tag == 'textarea':
                        field_selector = f'{form_selector} textarea[name="{field_name}"]'
                        await page.fill(field_selector, self.test_message)
                    else:
                        field_selector = f'{form_selector} input[name="{field_name}"]'
                        await page.fill(field_selector, "Test")
                except Exception as e:
                    logger.debug(f"Could not fill field {field_name}: {e}")
            
            # Submit form using form-specific selector
            submit_button = await page.query_selector(f'{form_selector} button[type="submit"], {form_selector} input[type="submit"]')
            if submit_button:
                initial_url = page.url
                await submit_button.click()
                await page.wait_for_load_state("networkidle", timeout=10000)
                
                final_url = page.url
                final_content = await page.content()
                
                result = {
                    'page_url': url,
                    'form_id': form_info['id'],
                    'submitted': True,
                    'redirected': final_url != initial_url,
                    'final_url': final_url,
                    'response_content': final_content[:5000],  # First 5000 chars
                    'success_indicators': []
                }
                
                # Look for success indicators
                content_lower = final_content.lower()
                if any(phrase in content_lower for phrase in ['thank you', 'thanks for', 'successfully submitted', 'received your']):
                    result['success_indicators'].append('success_message')
                if final_url != initial_url:
                    result['success_indicators'].append('redirect')
                if 'confirmation' in content_lower or 'confirm' in final_url.lower():
                    result['success_indicators'].append('confirmation_page')
                
                await page.close()
                return result
            
            await page.close()
            
        except Exception as e:
            logger.error(f"Form submission test failed for {url}: {e}")
        
        return None
    
    def _check_email_notifications(self, submission_result: Dict, url: str) -> List[Dict]:
        """
        Check if form submission appears to trigger email notifications
        """
        issues = []
        
        try:
            content = submission_result.get('response_content', '')
            soup = BeautifulSoup(content, 'html.parser')
            
            # Look for email confirmation indicators
            has_email_mention = False
            
            # Check for "check your email" messages
            text_lower = soup.get_text().lower()
            email_phrases = [
                'check your email',
                'sent you an email',
                'confirmation email',
                'email confirmation',
                'we\'ve emailed you',
                'email has been sent'
            ]
            
            for phrase in email_phrases:
                if phrase in text_lower:
                    has_email_mention = True
                    break
            
            # Check for mailto links
            mailto_links = soup.find_all('a', href=re.compile(r'^mailto:', re.I))
            
            # If no email indicators found and form submitted successfully
            if submission_result.get('success_indicators') and not has_email_mention:
                issues.append({
                    'page_url': url,
                    'form_id': submission_result['form_id'],
                    'issue_type': 'no_email_confirmation_message',
                    'details': 'Form submitted successfully but no email confirmation message detected',
                    'severity': 'low'
                })
            
        except Exception as e:
            logger.error(f"Email notification check failed: {e}")
        
        return issues
