from typing import Dict, List, Optional
from bs4 import BeautifulSoup
import re
import logging

logger = logging.getLogger(__name__)

class TrackingValidationService:
    """
    Enhanced Google Tag tracking validation
    Checks if key user interactions are properly tracked
    """
    
    def __init__(self):
        self.gtm_detected = False
        self.ga4_detected = False
        
    def detect_tracking_scripts(self, page_html: str) -> Dict[str, bool]:
        """
        Detect presence of GTM and GA4
        """
        soup = BeautifulSoup(page_html, 'html.parser')
        
        scripts = soup.find_all('script')
        page_text = ' '.join([script.get_text() for script in scripts])
        
        self.gtm_detected = 'googletagmanager.com/gtm.js' in page_text or 'GTM-' in page_text
        self.ga4_detected = 'gtag' in page_text or 'G-' in page_text or 'GA_MEASUREMENT_ID' in page_text
        
        return {
            'gtm': self.gtm_detected,
            'ga4': self.ga4_detected
        }
    
    def check_phone_tracking(self, page_html: str, page_url: str) -> Dict:
        """
        Check if phone number clicks have tracking setup
        """
        soup = BeautifulSoup(page_html, 'html.parser')
        
        phone_links = soup.find_all('a', href=re.compile(r'^tel:', re.IGNORECASE))
        
        if not phone_links:
            return {
                'page_url': page_url,
                'phone_numbers_found': 0,
                'tracking_detected': False,
                'status': 'not_applicable',
                'details': 'No phone numbers found on page'
            }
        
        tracked_phones = []
        untracked_phones = []
        
        for phone_link in phone_links:
            phone_number = phone_link.get('href', '').replace('tel:', '').strip()
            
            onclick = phone_link.get('onclick', '')
            data_event = phone_link.get('data-event', '')
            classes = ' '.join(phone_link.get('class', []))
            
            has_tracking = any([
                'gtag' in onclick.lower(),
                'dataLayer' in onclick.lower(),
                'track' in onclick.lower(),
                'ga(' in onclick.lower(),
                'event' in data_event.lower(),
                'track-phone' in classes.lower(),
                'gtm-phone' in classes.lower()
            ])
            
            if has_tracking:
                tracked_phones.append(phone_number)
            else:
                untracked_phones.append(phone_number)
        
        return {
            'page_url': page_url,
            'phone_numbers_found': len(phone_links),
            'tracked_count': len(tracked_phones),
            'untracked_count': len(untracked_phones),
            'tracking_detected': len(tracked_phones) > 0,
            'status': 'pass' if len(tracked_phones) == len(phone_links) else 'warning',
            'details': f'Found {len(phone_links)} phone number(s): {len(tracked_phones)} tracked, {len(untracked_phones)} untracked',
            'untracked_numbers': untracked_phones
        }
    
    def check_email_tracking(self, page_html: str, page_url: str) -> Dict:
        """
        Check if email clicks have tracking setup
        """
        soup = BeautifulSoup(page_html, 'html.parser')
        
        email_links = soup.find_all('a', href=re.compile(r'^mailto:', re.IGNORECASE))
        
        if not email_links:
            return {
                'page_url': page_url,
                'email_links_found': 0,
                'tracking_detected': False,
                'status': 'not_applicable',
                'details': 'No email links found on page'
            }
        
        tracked_emails = []
        untracked_emails = []
        
        for email_link in email_links:
            email_address = email_link.get('href', '').replace('mailto:', '').strip().split('?')[0]
            
            onclick = email_link.get('onclick', '')
            data_event = email_link.get('data-event', '')
            classes = ' '.join(email_link.get('class', []))
            
            has_tracking = any([
                'gtag' in onclick.lower(),
                'dataLayer' in onclick.lower(),
                'track' in onclick.lower(),
                'ga(' in onclick.lower(),
                'event' in data_event.lower(),
                'track-email' in classes.lower(),
                'gtm-email' in classes.lower()
            ])
            
            if has_tracking:
                tracked_emails.append(email_address)
            else:
                untracked_emails.append(email_address)
        
        return {
            'page_url': page_url,
            'email_links_found': len(email_links),
            'tracked_count': len(tracked_emails),
            'untracked_count': len(untracked_emails),
            'tracking_detected': len(tracked_emails) > 0,
            'status': 'pass' if len(tracked_emails) == len(email_links) else 'warning',
            'details': f'Found {len(email_links)} email link(s): {len(tracked_emails)} tracked, {len(untracked_emails)} untracked',
            'untracked_emails': untracked_emails
        }
    
    def check_form_tracking(self, page_html: str, page_url: str) -> Dict:
        """
        Check if form submissions have tracking setup
        """
        soup = BeautifulSoup(page_html, 'html.parser')
        
        forms = soup.find_all('form')
        
        if not forms:
            return {
                'page_url': page_url,
                'forms_found': 0,
                'tracking_detected': False,
                'status': 'not_applicable',
                'details': 'No forms found on page'
            }
        
        tracked_forms = []
        untracked_forms = []
        
        for idx, form in enumerate(forms):
            form_id = form.get('id', f'form-{idx}')
            
            onsubmit = form.get('onsubmit', '')
            form_classes = ' '.join(form.get('class', []))
            data_event = form.get('data-event', '')
            
            submit_button = form.find(['button', 'input'], attrs={'type': 'submit'})
            button_onclick = ''
            button_classes = ''
            if submit_button:
                button_onclick = submit_button.get('onclick', '')
                button_classes = ' '.join(submit_button.get('class', []))
            
            has_tracking = any([
                'gtag' in onsubmit.lower(),
                'dataLayer' in onsubmit.lower(),
                'track' in onsubmit.lower(),
                'ga(' in onsubmit.lower(),
                'gtag' in button_onclick.lower(),
                'dataLayer' in button_onclick.lower(),
                'event' in data_event.lower(),
                'track-form' in form_classes.lower(),
                'gtm-form' in form_classes.lower(),
                'track-submit' in button_classes.lower()
            ])
            
            if has_tracking:
                tracked_forms.append(form_id)
            else:
                untracked_forms.append(form_id)
        
        return {
            'page_url': page_url,
            'forms_found': len(forms),
            'tracked_count': len(tracked_forms),
            'untracked_count': len(untracked_forms),
            'tracking_detected': len(tracked_forms) > 0,
            'status': 'pass' if len(tracked_forms) == len(forms) else 'warning',
            'details': f'Found {len(forms)} form(s): {len(tracked_forms)} with tracking, {len(untracked_forms)} without tracking',
            'untracked_forms': untracked_forms
        }
    
    def check_call_tracking(self, page_html: str, page_url: str) -> Dict:
        """
        Check if call tracking services are integrated (CallRail, etc.)
        """
        soup = BeautifulSoup(page_html, 'html.parser')
        
        scripts = soup.find_all('script')
        page_text = ' '.join([script.get_text() for script in scripts])
        
        call_tracking_services = {
            'CallRail': 'callrail' in page_text.lower(),
            'CallTrackingMetrics': 'calltrackingmetrics' in page_text.lower(),
            'DialogTech': 'dialogtech' in page_text.lower(),
            'Invoca': 'invoca' in page_text.lower(),
            'ResponseTap': 'responsetap' in page_text.lower()
        }
        
        detected_services = [name for name, found in call_tracking_services.items() if found]
        
        return {
            'page_url': page_url,
            'call_tracking_detected': len(detected_services) > 0,
            'services_found': detected_services,
            'status': 'pass' if detected_services else 'not_found',
            'details': f'Call tracking services: {", ".join(detected_services)}' if detected_services else 'No call tracking detected'
        }
    
    def comprehensive_tracking_check(self, page_html: str, page_url: str) -> Dict:
        """
        Run all tracking checks on a single page
        
        Returns comprehensive tracking analysis
        """
        scripts_detected = self.detect_tracking_scripts(page_html)
        phone_check = self.check_phone_tracking(page_html, page_url)
        email_check = self.check_email_tracking(page_html, page_url)
        form_check = self.check_form_tracking(page_html, page_url)
        call_tracking_check = self.check_call_tracking(page_html, page_url)
        
        return {
            'page_url': page_url,
            'gtm_installed': scripts_detected['gtm'],
            'ga4_installed': scripts_detected['ga4'],
            'phone_tracking': phone_check,
            'email_tracking': email_check,
            'form_tracking': form_check,
            'call_tracking': call_tracking_check
        }
    
    def batch_check_tracking(self, pages_data: List[Dict]) -> Dict:
        """
        Check tracking across all pages
        
        pages_data: List of {'url': str, 'html': str}
        
        Returns summary of tracking issues
        """
        all_results = []
        
        pages_with_gtm = 0
        pages_with_ga4 = 0
        
        total_phone_issues = []
        total_email_issues = []
        total_form_issues = []
        
        for page_data in pages_data:
            result = self.comprehensive_tracking_check(
                page_data['html'],
                page_data['url']
            )
            all_results.append(result)
            
            if result['gtm_installed']:
                pages_with_gtm += 1
            if result['ga4_installed']:
                pages_with_ga4 += 1
            
            if result['phone_tracking']['status'] == 'warning':
                total_phone_issues.append(result['phone_tracking'])
            
            if result['email_tracking']['status'] == 'warning':
                total_email_issues.append(result['email_tracking'])
            
            if result['form_tracking']['status'] == 'warning':
                total_form_issues.append(result['form_tracking'])
        
        return {
            'total_pages_checked': len(pages_data),
            'gtm_coverage': f'{pages_with_gtm}/{len(pages_data)} pages',
            'ga4_coverage': f'{pages_with_ga4}/{len(pages_data)} pages',
            'phone_tracking_issues': total_phone_issues,
            'email_tracking_issues': total_email_issues,
            'form_tracking_issues': total_form_issues,
            'all_results': all_results
        }
