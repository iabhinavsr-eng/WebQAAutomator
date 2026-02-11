import os
from openai import OpenAI
from sqlalchemy.orm import Session
from ..models.site import Scan, Site
import logging

logger = logging.getLogger(__name__)

VALID_ROLES = {'user', 'assistant'}
MAX_MESSAGE_LENGTH = 1000
MAX_CONTEXT_CHARS = 8000


class ScanChatService:
    def __init__(self):
        self.openai_base_url = os.getenv('AI_INTEGRATIONS_OPENAI_BASE_URL')
        self.openai_api_key = os.getenv('AI_INTEGRATIONS_OPENAI_API_KEY')

        if not self.openai_base_url or not self.openai_api_key:
            raise ValueError("OpenAI credentials not found.")

        self.client = OpenAI(
            base_url=self.openai_base_url,
            api_key=self.openai_api_key
        )

    def _build_scan_context(self, scan: Scan, site: Site) -> str:
        categories = {}
        issues_by_severity = {'CRITICAL': [], 'HIGH': [], 'MEDIUM': [], 'LOW': []}
        pages_with_issues = {}

        for r in scan.audit_results:
            cat = r.category.value if r.category else 'Unknown'
            status = r.status.value if r.status else 'Unknown'
            severity = r.severity.value if r.severity else 'LOW'

            if cat not in categories:
                categories[cat] = {'pass': 0, 'fail': 0, 'warning': 0, 'info': 0}
            if status == 'PASS':
                categories[cat]['pass'] += 1
            elif status == 'FAIL':
                categories[cat]['fail'] += 1
            elif status == 'WARNING':
                categories[cat]['warning'] += 1
            elif status == 'INFO':
                categories[cat]['info'] += 1

            if status in ('FAIL', 'WARNING'):
                issue_text = f"[{cat}] {r.check_name}: {r.details[:150] if r.details else ''}"
                if r.page_url:
                    issue_text += f" (on {r.page_url})"
                issues_by_severity.get(severity, issues_by_severity['LOW']).append(issue_text)

                if r.page_url:
                    if r.page_url not in pages_with_issues:
                        pages_with_issues[r.page_url] = []
                    pages_with_issues[r.page_url].append(f"{r.check_name}: {r.details[:100] if r.details else ''}")

        context = f"""WEBSITE SCAN REPORT FOR: {site.url}
Scan Date: {scan.scan_date}
Overall Score: {scan.overall_score}/100
Grade: {scan.grade}
Pages Scanned: {scan.pages_scanned}
Total Issues Found: {scan.issues_found}

CATEGORY SCORES:
- Development: {scan.development_score}/100
- Design: {scan.design_score}/100
- Content: {scan.content_score}/100
- SEO: {scan.seo_score}/100
- Accessibility: {scan.accessibility_score}/100
- Performance: {scan.performance_score}/100

CATEGORY BREAKDOWN:
"""
        for cat, counts in categories.items():
            context += f"- {cat}: {counts['pass']} passed, {counts['fail']} failed, {counts['warning']} warnings\n"

        context += "\nISSUES BY PRIORITY:\n"
        for severity in ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW']:
            issues = issues_by_severity[severity]
            if issues:
                remaining_space = MAX_CONTEXT_CHARS - len(context)
                if remaining_space < 200:
                    context += f"\n{severity}: {len(issues)} issues (truncated for brevity)\n"
                    continue
                context += f"\n{severity} ({len(issues)}):\n"
                max_issues = min(len(issues), 20)
                for issue in issues[:max_issues]:
                    context += f"  - {issue}\n"
                if len(issues) > max_issues:
                    context += f"  ... and {len(issues) - max_issues} more\n"

        if len(context) < MAX_CONTEXT_CHARS:
            context += f"\nPAGES WITH ISSUES ({len(pages_with_issues)}):\n"
            for page_url, page_issues in list(pages_with_issues.items())[:15]:
                if len(context) > MAX_CONTEXT_CHARS:
                    break
                context += f"\n{page_url}:\n"
                for issue in page_issues[:3]:
                    context += f"  - {issue}\n"

        return context[:MAX_CONTEXT_CHARS + 500]

    def _validate_history(self, conversation_history: list) -> list:
        validated = []
        for msg in conversation_history[-10:]:
            if not isinstance(msg, dict):
                continue
            role = msg.get('role', '')
            content = msg.get('content', '')
            if role not in VALID_ROLES:
                continue
            if not isinstance(content, str) or not content.strip():
                continue
            validated.append({
                "role": role,
                "content": content[:MAX_MESSAGE_LENGTH]
            })
        return validated

    def chat(self, scan_id: int, message: str, conversation_history: list, db: Session) -> str:
        scan = db.query(Scan).filter(Scan.id == scan_id).first()
        if not scan:
            return "I couldn't find that scan. Please make sure you have a valid scan."

        site = db.query(Site).filter(Site.id == scan.site_id).first()
        if not site:
            return "I couldn't find the associated website for this scan."

        message = message[:MAX_MESSAGE_LENGTH]

        scan_context = self._build_scan_context(scan, site)

        system_prompt = f"""You are a helpful QA assistant that answers questions about a website quality scan. You have access to the complete scan results below. Answer questions conversationally and helpfully, always basing your answers on the actual scan data. If asked about something not covered in the scan, say so honestly.

When suggesting fixes, be specific and actionable. Reference exact pages and issues from the scan data. Keep responses concise but thorough.

{scan_context}"""

        messages = [{"role": "system", "content": system_prompt}]

        validated_history = self._validate_history(conversation_history)
        messages.extend(validated_history)

        messages.append({"role": "user", "content": message})

        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages,
                max_tokens=800,
                temperature=0.7
            )
            return response.choices[0].message.content
        except Exception as e:
            logger.error(f"Chat error: {e}")
            return "Sorry, I'm having trouble processing your question right now. Please try again."
