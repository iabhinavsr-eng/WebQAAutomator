# WebQA Automator - Usage Guide

## Quick Start

### 1. Create Your Account
- Click "First time? Create admin account" on the login page
- Enter your email and password
- Click "Create Admin Account"

### 2. Log In
- Use your credentials to access the dashboard

### 3. Scan a Website
On the dashboard, you'll see a "Scan New Site" form:

```
┌─────────────────────────────────────────┐
│  Scan New Site                          │
├─────────────────────────────────────────┤
│  [https://example.com]  [Scan Site]     │
└─────────────────────────────────────────┘
```

**Just enter any URL and click "Scan Site"!**

Examples:
- `https://example.com`
- `https://your-website.com`
- `https://any-public-website.com`

### 4. What Happens Next

The platform automatically:

1. **Crawls** up to 400 pages of the website
2. **Analyzes** each page for quality issues:
   - ❌ 404 errors and broken links
   - 📝 Missing meta titles/descriptions
   - 🖼️ Missing image alt text
   - ♿ Accessibility issues (form labels, ARIA)
   - ⚡ Performance problems
   - 🔍 SEO issues (canonical tags, heading structure)
   - 🔒 Non-HTTPS assets

3. **Calculates Scores** for 6 categories:
   - Development
   - Design
   - Content
   - SEO
   - Accessibility
   - Performance

4. **Generates** an overall grade (A-F)

### 5. View Results

Click "View Results" on any scanned site to see:

**Overview Tab:**
- Overall score and grade
- Number of pages scanned
- Total issues found
- Category score breakdown (pie chart)

**Category Tabs:**
- SEO issues
- Accessibility problems
- Performance bottlenecks
- Content issues
- Development errors

**PDF Report:**
- Click "Download PDF Report" for a professional summary
- Perfect for sharing with clients or team members

## Example Workflow

```bash
1. Login → Dashboard
2. Enter "https://mysite.com" → Click "Scan Site"
3. Wait 2-5 minutes (depending on site size)
4. Click "View Results"
5. Review issues by category
6. Download PDF report
7. Fix issues on your site
8. Scan again to verify improvements!
```

## API Usage (For Developers)

You can also trigger scans programmatically:

```bash
# Login and get token
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@example.com", "password": "yourpassword"}'

# Trigger scan
curl -X POST http://localhost:8000/api/sites/scan \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com", "max_pages": 400}'

# Get results
curl -X GET http://localhost:8000/api/sites/1/results \
  -H "Authorization: Bearer YOUR_TOKEN"
```

## Visual Regression Testing

Upload two screenshots to compare:

```bash
curl -X POST http://localhost:8000/api/visual-diff/compare \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -F "baseline=@baseline.png" \
  -F "current=@current.png"
```

Returns a diff image showing pixel-level differences.

## Tips

- **First Scan:** Start with a small site to see how it works
- **Regular Scans:** Re-scan weekly to track quality improvements
- **Fix & Verify:** After fixing issues, scan again to verify your changes
- **Reports:** Download PDF reports to share with stakeholders

## What Gets Checked

### SEO (Search Engine Optimization)
- Meta titles and descriptions
- Image alt text
- Canonical tags
- Heading structure (H1, H2, etc.)
- Broken links

### Accessibility
- Form labels and ARIA attributes
- Button text and labels
- Link text
- Heading hierarchy
- Image alt text

### Performance
- Page load times
- PageSpeed Insights scores
- Render-blocking resources
- Server response times

### Content
- H1 tag presence and uniqueness
- Content structure
- Heading hierarchy

### Development
- 404 errors
- Server errors (500+)
- HTTPS usage
- Redirect loops

## Need Help?

- Check the API docs at `/docs` (Swagger UI)
- All endpoints are documented with examples
- Authentication is required for all scans
