import { useState, useMemo, useEffect, useRef } from 'react'
import axios from 'axios'
import toast from 'react-hot-toast'
import ScanChatWidget from '../components/ScanChatWidget'

const CATEGORY_TOOLTIPS = {
  'SEO': 'Search Engine Optimization - How well the page is optimized for search engines',
  'CONTENT': 'Content Quality - Checks for essential content elements like CTAs, contact info, and text quality',
  'DEVELOPMENT': 'Development Best Practices - Technical checks for HTTPS, server errors, and page load issues',
  'DESIGN': 'Design & Visual - Layout consistency, responsive design, and visual quality checks',
  'ACCESSIBILITY': 'Accessibility - Ensures the site is usable by people with disabilities',
  'PERFORMANCE': 'Performance - Page load speed and optimization checks',
}

const SEVERITY_TOOLTIPS = {
  'critical': 'Critical - Must fix immediately, severely impacts user experience or functionality',
  'high': 'High - Should be fixed soon, significantly affects quality',
  'medium': 'Medium - Should be addressed, moderate impact on quality',
  'low': 'Low - Minor issue, nice to have improvement',
  'info': 'Informational - Reference data, no action needed',
}

const CHECK_NAME_TOOLTIPS = {
  'Missing Alt Text': 'Images without alt text are invisible to screen readers and search engines',
  'Poor Quality Alt Text': 'Alt text exists but is too generic, too short, or not descriptive enough',
  'Missing Meta Description': 'Meta descriptions appear in search results and help click-through rates',
  'Missing Title': 'Page titles appear in browser tabs and search results',
  'Missing H1': 'H1 is the main heading - every page should have exactly one',
  'Multiple H1s': 'Having multiple H1 tags confuses search engines about the page topic',
  'Missing Canonical Tag': 'Canonical tags prevent duplicate content issues in search engines',
  'Missing Schema Markup': 'Schema markup helps search engines understand your content better',
  'Missing Sitemap': 'Sitemaps help search engines discover and index all your pages',
  'Missing Robots.txt': 'Robots.txt tells search engines which pages to crawl',
  'Missing Call-to-Action': 'Pages should guide visitors toward a desired action (call, form, purchase)',
  'Missing Analytics Tracking': "No Google Analytics or Tag Manager detected - you can't measure traffic",
  'Missing Favicon': 'The small icon shown in browser tabs - improves brand recognition',
  'Non-HTTPS Asset': 'Loading resources over HTTP on an HTTPS page creates security warnings',
  '404 Error': 'Broken link - the linked page does not exist',
  'Generic Link Text': 'Link text like "click here" or "read more" is bad for accessibility and SEO',
  'Non-SEO-Friendly URL': 'URLs with random characters or excessive parameters hurt SEO',
  'Copyright Year': 'Checks if the copyright year is current',
  'Outdated Copyright Year': 'The copyright year in the footer is not the current year',
  'Business Name Inconsistency': 'The business name is spelled differently across pages',
  'Spelling Errors': 'Spelling mistakes found on the page',
  'Page SEO Metadata': 'Shows the current title and meta description for this page',
  'Phone Click Tracking Missing': 'Phone number clicks are not being tracked in analytics',
  'Email Click Tracking Missing': 'Email link clicks are not being tracked in analytics',
  'Form Submit Tracking Missing': 'Form submissions are not being tracked in analytics',
  'Responsive Layout Issue': 'Content overflows or displays incorrectly on some screen sizes',
  'Large Images (>200KB)': 'Large images slow down page load - consider compressing them',
  'Non-WebP Images': 'WebP format is smaller than JPEG/PNG - improves load speed',
  'Duplicate Image': 'The same image appears multiple times on the page',
  'Page Timeout': 'The page took too long to load',
  'Server Error': 'The server returned an error (5xx status code)',
  'Redirect': 'The URL redirects to a different page',
}

function PublicScanner() {
  const [url, setUrl] = useState('')
  const [scanning, setScanning] = useState(false)
  const [results, setResults] = useState(null)
  const [scanId, setScanId] = useState(null)
  const [selectedPage, setSelectedPage] = useState(null)
  const [progress, setProgress] = useState(0)
  const [progressPhase, setProgressPhase] = useState('')
  const [pagesCrawled, setPagesCrawled] = useState(0)
  const [totalPages, setTotalPages] = useState(0)
  const pollingIntervalRef = useRef(null)

  useEffect(() => {
    return () => {
      if (pollingIntervalRef.current) {
        clearInterval(pollingIntervalRef.current)
      }
    }
  }, [])

  const handleScan = async (e) => {
    e.preventDefault()
    if (!url) return

    if (pollingIntervalRef.current) {
      clearInterval(pollingIntervalRef.current)
    }

    setScanning(true)
    setResults(null)
    setProgress(0)
    setProgressPhase('starting')
    setPagesCrawled(0)
    setTotalPages(0)
    
    try {
      const response = await axios.post('/api/public/scan', { url })
      toast.success('Scan started! Results will appear below in a few moments.')
      setScanId(response.data.scan_id)
      
      pollForResults(response.data.scan_id)
    } catch (error) {
      toast.error('Failed to start scan. Please check the URL and try again.')
      setScanning(false)
      setProgress(0)
      setProgressPhase('')
    }
  }

  const pollForResults = async (id) => {
    const maxAttempts = 300
    let attempts = 0

    const checkResults = async () => {
      attempts++
      
      if (attempts > maxAttempts) {
        clearInterval(pollingIntervalRef.current)
        pollingIntervalRef.current = null
        setScanning(false)
        setProgress(0)
        setProgressPhase('')
        toast.error('Scan is taking longer than expected. The site may be too large or complex.')
        return
      }

      try {
        const response = await axios.get(`/api/public/results/${id}`)
        const data = response.data
        
        if (data.status === 'failed' || data.overall_score === -1) {
          clearInterval(pollingIntervalRef.current)
          pollingIntervalRef.current = null
          setScanning(false)
          setProgress(0)
          setProgressPhase('')
          const msg = data.error_message || 'Scan failed. Please try again or contact support.'
          toast.error(msg, { duration: 8000 })
        } else if (data.status === 'scanning' && data.progress) {
          const p = data.progress
          setPagesCrawled(p.pages_crawled || 0)
          setTotalPages(p.total_pages || 0)
          setProgressPhase(p.phase || 'crawling')
          
          if (p.phase === 'scoring') {
            setProgress(prev => Math.max(prev, 95))
          } else if (p.phase === 'analyzing') {
            setProgress(prev => Math.max(prev, 85 + Math.min(attempts * 0.5, 10)))
          } else if (p.phase === 'crawling' && p.total_pages > 0) {
            const crawlProgress = Math.min((p.pages_crawled / p.total_pages) * 80, 80)
            setProgress(prev => Math.max(prev, Math.round(crawlProgress + 5)))
          } else {
            setProgress(prev => Math.max(prev, 3))
          }
        } else if (data.status === 'completed') {
          clearInterval(pollingIntervalRef.current)
          pollingIntervalRef.current = null
          setProgress(100)
          setProgressPhase('complete')
          setResults(data)
          setScanning(false)
          toast.success('Scan completed!')
        }
      } catch (error) {
        console.error('Polling error:', error)
      }
    }

    checkResults()

    pollingIntervalRef.current = setInterval(checkResults, 2000)
  }

  const getGradeColor = (score) => {
    if (score >= 90) return 'text-green-600'
    if (score >= 80) return 'text-orange-600'
    if (score >= 70) return 'text-yellow-600'
    if (score >= 60) return 'text-orange-600'
    return 'text-red-600'
  }

  const getStatusColor = (status) => {
    const colors = {
      pass: 'bg-green-100 text-green-800',
      fail: 'bg-red-100 text-red-800',
      warning: 'bg-yellow-100 text-yellow-800',
    }
    return colors[status] || 'bg-gray-100 text-gray-800'
  }


  const handleDownloadErrorsReport = async () => {
    if (!scanId) return

    try {
      const response = await axios.get(`/api/reports/errors/${scanId}`, {
        responseType: 'blob',
      })
      const url = window.URL.createObjectURL(new Blob([response.data]))
      const link = document.createElement('a')
      link.href = url
      link.setAttribute('download', `errors_report_${scanId}.pdf`)
      document.body.appendChild(link)
      link.click()
      link.remove()
      toast.success('Error report downloaded!')
    } catch (error) {
      toast.error('Failed to download error report')
    }
  }

  const handleDownloadBackup = async () => {
    if (!scanId) return
    try {
      toast.loading('Building backup zip...', { id: 'backup' })
      const response = await axios.get(`/api/reports/backup/${scanId}`, {
        responseType: 'blob',
      })
      const url = window.URL.createObjectURL(new Blob([response.data], { type: 'application/zip' }))
      const link = document.createElement('a')
      link.href = url
      link.setAttribute('download', `webqa_backup_${scanId}.zip`)
      document.body.appendChild(link)
      link.click()
      link.remove()
      toast.success('Backup downloaded!', { id: 'backup' })
    } catch (error) {
      toast.error('Failed to download backup', { id: 'backup' })
    }
  }

  const [expandedSections, setExpandedSections] = useState({
    main_nav: true,
    services: false,
    service_areas: false,
    other: false
  })

  const toggleSection = (section) => {
    setExpandedSections(prev => ({
      ...prev,
      [section]: !prev[section]
    }))
  }

  const groupedResults = useMemo(() => {
    if (!results?.grouped_results) {
      return null
    }
    
    const filterIssuesOnly = (pages) => {
      return pages.filter(page => {
        const hasIssues = page.issues.some(i => 
          i.status === 'fail' || i.status === 'warning' || i.check_name === 'Page SEO Metadata'
        )
        return hasIssues
      }).map(page => ({
        ...page,
        issues: page.issues.filter(i => 
          i.status === 'fail' || i.status === 'warning' || i.check_name === 'Page SEO Metadata'
        )
          .sort((a, b) => {
            if (a.check_name === 'Page SEO Metadata') return 1
            if (b.check_name === 'Page SEO Metadata') return -1
            const severityOrder = { critical: 0, high: 1, medium: 2, low: 3, info: 4 }
            return (severityOrder[a.severity] || 999) - (severityOrder[b.severity] || 999)
          }),
        errorCount: page.issues.filter(i => i.status === 'fail').length,
        warningCount: page.issues.filter(i => i.status === 'warning').length
      }))
    }
    
    return {
      main_nav: filterIssuesOnly(results.grouped_results.main_nav || []),
      services: filterIssuesOnly(results.grouped_results.services || []),
      service_areas: filterIssuesOnly(results.grouped_results.service_areas || []),
      other: filterIssuesOnly(results.grouped_results.other || []),
      summary: results.grouped_results.summary || {}
    }
  }, [results])

  const Tooltip = ({ children, text }) => {
    if (!text) return children
    return (
      <span className="relative group/tip inline-flex">
        {children}
        <span className="invisible group-hover/tip:visible absolute bottom-full left-1/2 -translate-x-1/2 mb-2 px-3 py-2 text-xs text-white bg-gray-900 rounded-lg shadow-lg whitespace-normal max-w-[250px] w-max z-50 pointer-events-none">
          {text}
          <span className="absolute top-full left-1/2 -translate-x-1/2 border-4 border-transparent border-t-gray-900"></span>
        </span>
      </span>
    )
  }

  const IssueCard = ({ issue, getStatusColor }) => {
    const borderColor = issue.status === 'fail' ? 'border-l-red-500' :
      issue.status === 'warning' ? 'border-l-yellow-500' : 'border-l-blue-400'

    return (
      <div className={`bg-white p-3 rounded-lg border border-gray-200 border-l-4 ${borderColor}`}>
        <div className="flex items-start gap-3">
          <div className="flex-1">
            <div className="flex items-center gap-2 mb-1 flex-wrap">
              <Tooltip text={CATEGORY_TOOLTIPS[issue.category?.toUpperCase()]}>
                <span className="text-xs font-semibold text-gray-600 cursor-help">{issue.category}</span>
              </Tooltip>
              <Tooltip text={SEVERITY_TOOLTIPS[issue.severity]}>
                <span className={`px-2 py-0.5 text-xs font-semibold rounded cursor-help ${
                  issue.severity === 'critical' ? 'bg-red-100 text-red-800' :
                  issue.severity === 'high' ? 'bg-orange-100 text-orange-800' :
                  issue.severity === 'medium' ? 'bg-yellow-100 text-yellow-800' :
                  'bg-gray-100 text-gray-800'
                }`}>
                  {issue.severity}
                </span>
              </Tooltip>
              <span className={`px-2 py-0.5 text-xs font-semibold rounded-full ${getStatusColor(issue.status)}`}>
                {issue.status}
              </span>
            </div>
            <Tooltip text={CHECK_NAME_TOOLTIPS[issue.check_name]}>
              <div className={`font-medium text-gray-900 text-sm ${CHECK_NAME_TOOLTIPS[issue.check_name] ? 'cursor-help' : ''}`}>{issue.check_name}</div>
            </Tooltip>
            {issue.details && (
              <div className="text-xs text-gray-600 mt-1">{issue.details}</div>
            )}
            {(issue.current_text || issue.suggested_text) && (
              <div className="mt-2 space-y-1 text-xs">
                {issue.current_text && (
                  <div className="flex items-start gap-2">
                    <span className="text-gray-500 font-medium shrink-0">Current:</span>
                    <span className="bg-red-100 text-red-700 px-2 py-0.5 rounded">"{issue.current_text}"</span>
                  </div>
                )}
                {issue.suggested_text && (
                  <div className="flex items-start gap-2">
                    <span className="text-gray-500 font-medium shrink-0">Suggested:</span>
                    <span className="bg-green-100 text-green-700 px-2 py-0.5 rounded">"{issue.suggested_text}"</span>
                  </div>
                )}
              </div>
            )}
            {issue.check_name === 'Page SEO Metadata' && (
              <div className="mt-2 space-y-1 text-xs">
                <div className="flex items-start gap-2">
                  <span className="text-gray-500 font-medium shrink-0 w-24">Title:</span>
                  <span className="text-gray-800">{issue.meta_title || '(missing)'}</span>
                </div>
                <div className="flex items-start gap-2">
                  <span className="text-gray-500 font-medium shrink-0 w-24">Description:</span>
                  <span className="text-gray-600 text-xs">{issue.meta_description || '(missing)'}</span>
                </div>
              </div>
            )}
            {(issue.misspelled_word || issue.correct_word) && (
              <div className="mt-2 space-y-1 text-xs">
                {issue.misspelled_word && (
                  <div className="flex items-start gap-2">
                    <span className="text-gray-500 font-medium shrink-0">Found:</span>
                    <span className="bg-red-100 text-red-700 px-2 py-0.5 rounded">"{issue.misspelled_word}"</span>
                  </div>
                )}
                {issue.correct_word && (
                  <div className="flex items-start gap-2">
                    <span className="text-gray-500 font-medium shrink-0">Correct:</span>
                    <span className="bg-green-100 text-green-700 px-2 py-0.5 rounded">"{issue.correct_word}"</span>
                  </div>
                )}
              </div>
            )}
          </div>
          {issue.image_src && (
            <div className="flex-shrink-0">
              <a href={issue.image_src} target="_blank" rel="noopener noreferrer">
                <img 
                  src={issue.image_src} 
                  alt="Issue reference" 
                  className="w-16 h-16 object-cover rounded border border-gray-300 hover:border-orange-500 transition-colors"
                  onError={(e) => { e.target.style.display = 'none' }}
                />
              </a>
            </div>
          )}
        </div>
      </div>
    )
  }

  const PageIssueCard = ({ page, getStatusColor }) => {
    const [expanded, setExpanded] = useState(false)

    const fails = page.issues.filter(i => i.status === 'fail')
    const warnings = page.issues.filter(i => i.status === 'warning')
    const info = page.issues.filter(i => i.status !== 'fail' && i.status !== 'warning')
    
    return (
      <div className="bg-white rounded-lg border border-gray-200 shadow-sm overflow-hidden">
        <button
          onClick={() => setExpanded(!expanded)}
          className="w-full p-4 flex items-center justify-between hover:bg-gray-50 transition-colors"
        >
          <div className="flex items-center gap-3">
            <span className="font-medium text-gray-900">{page.display_name}</span>
            <div className="flex items-center gap-2">
              {page.errorCount > 0 && (
                <span className="px-2 py-0.5 text-xs font-semibold rounded-full bg-red-100 text-red-800">
                  {page.errorCount} errors
                </span>
              )}
              {page.warningCount > 0 && (
                <span className="px-2 py-0.5 text-xs font-semibold rounded-full bg-yellow-100 text-yellow-800">
                  {page.warningCount} warnings
                </span>
              )}
            </div>
          </div>
          <svg className={`w-5 h-5 text-gray-500 transition-transform ${expanded ? 'rotate-180' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
          </svg>
        </button>
        
        {expanded && (
          <div className="border-t border-gray-200 p-4 bg-gray-50">
            <a 
              href={page.url} 
              target="_blank" 
              rel="noopener noreferrer"
              className="text-orange-600 hover:text-orange-800 text-sm underline block mb-4"
            >
              {page.url}
            </a>
            <div className="space-y-4">
              {fails.length > 0 && (
                <div className="border-l-4 border-l-red-500 pl-3">
                  <h4 className="text-xs font-semibold text-red-700 uppercase tracking-wide mb-2">Issues</h4>
                  <div className="space-y-3">
                    {fails.map((issue, idx) => (
                      <IssueCard key={`fail-${idx}`} issue={issue} getStatusColor={getStatusColor} />
                    ))}
                  </div>
                </div>
              )}
              {warnings.length > 0 && (
                <div className="border-l-4 border-l-yellow-500 pl-3">
                  <h4 className="text-xs font-semibold text-yellow-700 uppercase tracking-wide mb-2">Warnings</h4>
                  <div className="space-y-3">
                    {warnings.map((issue, idx) => (
                      <IssueCard key={`warn-${idx}`} issue={issue} getStatusColor={getStatusColor} />
                    ))}
                  </div>
                </div>
              )}
              {info.length > 0 && (
                <div className="border-l-4 border-l-blue-400 pl-3">
                  <div className="space-y-3">
                    {info.map((issue, idx) => (
                      <IssueCard key={`info-${idx}`} issue={issue} getStatusColor={getStatusColor} />
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-gradient-to-b from-gray-900 via-gray-800 to-gray-900">
      <div className="container mx-auto px-4 py-8">
        <div className="max-w-4xl mx-auto">
          <div className="text-center mb-10 text-white">
            <div className="flex justify-center items-center mb-6">
              <div className="flex items-center gap-3">
                <div className="w-12 h-12 bg-orange-500 rounded-xl flex items-center justify-center shadow-lg">
                  <svg className="w-8 h-8 text-white" fill="currentColor" viewBox="0 0 24 24">
                    <path d="M19.35 10.04C18.67 6.59 15.64 4 12 4 9.11 4 6.6 5.64 5.35 8.04 2.34 8.36 0 10.91 0 14c0 3.31 2.69 6 6 6h13c2.76 0 5-2.24 5-5 0-2.64-2.05-4.78-4.65-4.96zM19 18H6c-2.21 0-4-1.79-4-4s1.79-4 4-4h.71C7.37 7.69 9.48 6 12 6c3.04 0 5.5 2.46 5.5 5.5v.5H19c1.66 0 3 1.34 3 3s-1.34 3-3 3z"/>
                  </svg>
                </div>
                <span className="text-2xl font-semibold text-white">Webware.ai</span>
              </div>
            </div>
            <h1 className="text-5xl font-bold mb-3 bg-gradient-to-r from-orange-400 to-orange-600 bg-clip-text text-transparent">
              WebQA Automator
            </h1>
            <p className="text-xl text-gray-300">Automated Website Quality Analysis</p>
            <p className="text-sm mt-3 text-gray-400">Powered by AI | Test any website for SEO, Accessibility, Performance & more</p>
            <div className="mt-4">
              <a 
                href="/newsletter" 
                className="inline-flex items-center gap-2 px-4 py-2 bg-gray-700 hover:bg-gray-600 text-white rounded-lg transition-colors text-sm"
              >
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" />
                </svg>
                Newsletter QC
              </a>
            </div>
          </div>

          <div className="bg-white/95 backdrop-blur-sm rounded-2xl shadow-2xl p-8 mb-6 border border-gray-200">
            <h2 className="text-2xl font-semibold mb-6 text-gray-800 flex items-center gap-3">
              <svg className="w-7 h-7 text-orange-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
              </svg>
              Scan a Website
            </h2>
            <form onSubmit={handleScan} className="space-y-5">
              <div className="relative">
                <input
                  type="url"
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  placeholder="Enter website URL (e.g., https://example.com)"
                  className="w-full px-5 py-4 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-orange-500 focus:border-orange-500 text-lg transition-all duration-200"
                  required
                />
              </div>
              <button
                type="submit"
                disabled={scanning}
                className="w-full bg-gradient-to-r from-orange-500 to-orange-600 text-white py-4 px-6 rounded-xl hover:from-orange-600 hover:to-orange-700 transition-all duration-200 disabled:opacity-50 text-lg font-semibold shadow-lg hover:shadow-xl transform hover:-translate-y-0.5"
              >
                {scanning ? 'Scanning... This may take 2-3 minutes' : 'Start Free QA Scan'}
              </button>
            </form>
            <div className="mt-6 flex flex-wrap justify-center gap-4 text-sm text-gray-500">
              <span className="flex items-center gap-1">
                <svg className="w-4 h-4 text-green-500" fill="currentColor" viewBox="0 0 20 20"><path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd"/></svg>
                34+ Quality Checks
              </span>
              <span className="flex items-center gap-1">
                <svg className="w-4 h-4 text-green-500" fill="currentColor" viewBox="0 0 20 20"><path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd"/></svg>
                Up to 100 Pages
              </span>
              <span className="flex items-center gap-1">
                <svg className="w-4 h-4 text-green-500" fill="currentColor" viewBox="0 0 20 20"><path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd"/></svg>
                PDF Report
              </span>
            </div>
          </div>

          {scanning && (
            <div className="bg-white rounded-lg shadow-xl p-8 mb-6">
              <div className="text-center">
                <h3 className="text-xl font-semibold mb-4">
                  {progressPhase === 'scoring' ? 'Calculating scores...' :
                   progressPhase === 'analyzing' ? 'Analyzing quality metrics...' :
                   progressPhase === 'crawling' ? 'Crawling your website...' :
                   'Starting scan...'}
                </h3>
                <div className="w-full bg-gray-200 rounded-full h-6 mb-4 overflow-hidden">
                  <div 
                    className="bg-orange-600 h-6 rounded-full transition-all duration-700 ease-out flex items-center justify-center"
                    style={{ width: `${Math.max(progress, 3)}%` }}
                  >
                    {progress > 8 && (
                      <span className="text-white text-sm font-semibold">
                        {Math.round(progress)}%
                      </span>
                    )}
                  </div>
                </div>
                <p className="text-gray-600">
                  {progressPhase === 'scoring'
                    ? `Almost done — finalizing your report`
                    : progressPhase === 'crawling' && pagesCrawled > 0
                    ? `Crawled ${pagesCrawled} of ~${totalPages} pages`
                    : progressPhase === 'analyzing'
                    ? `Finished crawling ${pagesCrawled} pages — now running quality checks`
                    : 'Connecting to site and discovering pages...'}
                </p>
              </div>
            </div>
          )}

          {results && (
            <div className="space-y-6">
              <div className="bg-white rounded-lg shadow-xl p-8">
                <h2 className="text-2xl font-semibold mb-6">Scan Results</h2>
                
                <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-6">
                  <div className="text-center p-4 bg-gray-50 rounded-lg">
                    <div className="text-sm text-gray-600 mb-1">Overall Score</div>
                    <div className={`text-4xl font-bold ${getGradeColor(results.overall_score)}`}>
                      {results.overall_score.toFixed(1)}
                    </div>
                    <div className="text-2xl font-semibold text-gray-700">{results.grade}</div>
                  </div>
                  
                  <div className="text-center p-4 bg-gray-50 rounded-lg">
                    <div className="text-sm text-gray-600 mb-1">Pages Scanned</div>
                    <div className="text-4xl font-bold text-orange-600">{results.pages_scanned}</div>
                  </div>
                  
                  <div className="text-center p-4 bg-gray-50 rounded-lg">
                    <div className="text-sm text-gray-600 mb-1">Issues Found</div>
                    <div className="text-4xl font-bold text-red-600">{results.issues_found}</div>
                  </div>
                </div>

                <div className="mb-6">
                  <h3 className="text-lg font-semibold mb-4">Category Scores</h3>
                  <div className="space-y-3">
                    {[
                      { name: 'Development', score: results.development_score },
                      { name: 'Design', score: results.design_score },
                      { name: 'Content', score: results.content_score },
                      { name: 'SEO', score: results.seo_score },
                      { name: 'Accessibility', score: results.accessibility_score },
                      { name: 'Performance', score: results.performance_score },
                    ].map((category) => (
                      <div key={category.name} className="flex items-center">
                        <div className="w-32 font-medium">{category.name}</div>
                        <div className="flex-1 bg-gray-200 rounded-full h-4 mr-4">
                          <div
                            className={`h-4 rounded-full ${
                              category.score >= 80 ? 'bg-green-500' :
                              category.score >= 60 ? 'bg-yellow-500' : 'bg-red-500'
                            }`}
                            style={{ width: `${category.score}%` }}
                          ></div>
                        </div>
                        <div className="w-16 text-right font-semibold">{category.score.toFixed(1)}</div>
                      </div>
                    ))}
                  </div>
                </div>

                {results.screenshots && results.screenshots.length > 0 && (
                  <div className="mb-6">
                    <h3 className="text-lg font-semibold mb-4 flex items-center gap-2">
                      <svg className="w-5 h-5 text-orange-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
                      </svg>
                      Browser Screenshots
                    </h3>
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                      {results.screenshots.map((screenshot, idx) => (
                        <div key={idx} className="border rounded-lg overflow-hidden bg-gray-50">
                          <div className="p-3 bg-gray-100 border-b">
                            <div className="font-medium text-gray-800">{screenshot.viewport}</div>
                            <div className="text-sm text-gray-500">
                              {screenshot.browser} on {screenshot.platform}
                            </div>
                          </div>
                          <a 
                            href={screenshot.url} 
                            target="_blank" 
                            rel="noopener noreferrer"
                            className="block"
                          >
                            <img 
                              src={screenshot.url} 
                              alt={`${screenshot.viewport} screenshot`}
                              className="w-full h-48 object-cover hover:opacity-90 transition-opacity"
                              onError={(e) => {
                                e.target.onerror = null;
                                e.target.src = 'data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><rect fill="%23f3f4f6" width="100" height="100"/><text x="50%" y="50%" text-anchor="middle" fill="%239ca3af">No Preview</text></svg>';
                              }}
                            />
                          </a>
                          <div className="p-2 text-center">
                            <a 
                              href={screenshot.url} 
                              target="_blank" 
                              rel="noopener noreferrer"
                              className="text-sm text-orange-600 hover:text-orange-700"
                            >
                              View Full Size
                            </a>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div className="mb-6 grid grid-cols-1 md:grid-cols-2 gap-3">
                  <div>
                    <button
                      onClick={handleDownloadErrorsReport}
                      className="w-full bg-red-600 text-white py-3 px-6 rounded-lg hover:bg-red-700 transition-colors font-semibold flex items-center justify-center gap-2"
                    >
                      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                      </svg>
                      Download Error Report (PDF)
                    </button>
                    <p className="text-sm text-gray-500 text-center mt-2">
                      Detailed PDF of all {results.issues_found} errors with URLs
                    </p>
                  </div>
                  <div>
                    <button
                      onClick={handleDownloadBackup}
                      className="w-full bg-orange-600 text-white py-3 px-6 rounded-lg hover:bg-orange-700 transition-colors font-semibold flex items-center justify-center gap-2"
                    >
                      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 8h14M5 8a2 2 0 110-4h14a2 2 0 110 4M5 8v10a2 2 0 002 2h10a2 2 0 002-2V8m-9 4h4" />
                      </svg>
                      Download Full Backup (ZIP)
                    </button>
                    <p className="text-sm text-gray-500 text-center mt-2">
                      PDFs, JSON results, and screenshots in one zip
                    </p>
                  </div>
                </div>

                {groupedResults && (
                  <div>
                    <h3 className="text-lg font-semibold mb-4">Issues by Page</h3>
                    
                    {/* Main Navigation Pages */}
                    {groupedResults.main_nav.length > 0 && (
                      <div className="mb-6">
                        <button
                          onClick={() => toggleSection('main_nav')}
                          className="w-full flex items-center justify-between p-3 bg-orange-50 rounded-lg hover:bg-orange-100 transition-colors"
                        >
                          <div className="flex items-center gap-2">
                            <span className="font-semibold text-orange-800">Main Pages</span>
                            <span className="text-sm text-orange-600">({groupedResults.main_nav.length} pages with issues)</span>
                          </div>
                          <svg className={`w-5 h-5 text-orange-600 transition-transform ${expandedSections.main_nav ? 'rotate-180' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                          </svg>
                        </button>
                        {expandedSections.main_nav && (
                          <div className="mt-2 space-y-2">
                            {groupedResults.main_nav.map((page, pageIdx) => (
                              <PageIssueCard key={pageIdx} page={page} getStatusColor={getStatusColor} />
                            ))}
                          </div>
                        )}
                      </div>
                    )}

                    {/* Service Pages */}
                    {groupedResults.services.length > 0 && (
                      <div className="mb-6">
                        <button
                          onClick={() => toggleSection('services')}
                          className="w-full flex items-center justify-between p-3 bg-purple-50 rounded-lg hover:bg-purple-100 transition-colors"
                        >
                          <div className="flex items-center gap-2">
                            <span className="font-semibold text-purple-800">Service Pages</span>
                            <span className="text-sm text-purple-600">({groupedResults.services.length} pages with issues)</span>
                          </div>
                          <svg className={`w-5 h-5 text-purple-600 transition-transform ${expandedSections.services ? 'rotate-180' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                          </svg>
                        </button>
                        {expandedSections.services && (
                          <div className="mt-2 space-y-2">
                            {groupedResults.services.map((page, pageIdx) => (
                              <PageIssueCard key={pageIdx} page={page} getStatusColor={getStatusColor} />
                            ))}
                          </div>
                        )}
                      </div>
                    )}

                    {/* Service Area Pages */}
                    {groupedResults.service_areas.length > 0 && (
                      <div className="mb-6">
                        <button
                          onClick={() => toggleSection('service_areas')}
                          className="w-full flex items-center justify-between p-3 bg-green-50 rounded-lg hover:bg-green-100 transition-colors"
                        >
                          <div className="flex items-center gap-2">
                            <span className="font-semibold text-green-800">Service Area Pages</span>
                            <span className="text-sm text-green-600">({groupedResults.service_areas.length} pages with issues)</span>
                          </div>
                          <svg className={`w-5 h-5 text-green-600 transition-transform ${expandedSections.service_areas ? 'rotate-180' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                          </svg>
                        </button>
                        {expandedSections.service_areas && (
                          <div className="mt-2 space-y-2">
                            {groupedResults.service_areas.map((page, pageIdx) => (
                              <PageIssueCard key={pageIdx} page={page} getStatusColor={getStatusColor} />
                            ))}
                          </div>
                        )}
                      </div>
                    )}

                    {/* Other Pages */}
                    {groupedResults.other.length > 0 && (
                      <div className="mb-6">
                        <button
                          onClick={() => toggleSection('other')}
                          className="w-full flex items-center justify-between p-3 bg-gray-100 rounded-lg hover:bg-gray-200 transition-colors"
                        >
                          <div className="flex items-center gap-2">
                            <span className="font-semibold text-gray-800">Other Pages (Blog, etc.)</span>
                            <span className="text-sm text-gray-600">({groupedResults.other.length} pages with issues)</span>
                          </div>
                          <svg className={`w-5 h-5 text-gray-600 transition-transform ${expandedSections.other ? 'rotate-180' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                          </svg>
                        </button>
                        {expandedSections.other && (
                          <div className="mt-2 space-y-2">
                            {groupedResults.other.map((page, pageIdx) => (
                              <PageIssueCard key={pageIdx} page={page} getStatusColor={getStatusColor} />
                            ))}
                          </div>
                        )}
                      </div>
                    )}

                    {groupedResults.main_nav.length === 0 && groupedResults.services.length === 0 && 
                     groupedResults.service_areas.length === 0 && groupedResults.other.length === 0 && (
                      <div className="text-center text-gray-500 py-8">
                        No issues found on any pages!
                      </div>
                    )}
                  </div>
                )}
              </div>

              <div className="bg-white rounded-lg shadow-xl p-8 text-center">
                <h3 className="text-xl font-semibold mb-2">Want More Features?</h3>
                <p className="text-gray-600 mb-4">
                  Create a free account to access historical tracking, trend analysis, and advanced analytics
                </p>
                <a
                  href="/login"
                  className="inline-block bg-orange-600 text-white py-2 px-6 rounded-lg hover:bg-orange-700 transition-colors"
                >
                  Create Free Account
                </a>
              </div>
            </div>
          )}
        </div>
      </div>
      {results && results.status === 'completed' && results.id && (
        <ScanChatWidget scanId={results.id} />
      )}
    </div>
  )
}

export default PublicScanner
