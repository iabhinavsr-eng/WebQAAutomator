import { useState, useMemo, useEffect, useRef } from 'react'
import axios from 'axios'
import toast from 'react-hot-toast'

function PublicScanner() {
  const [url, setUrl] = useState('')
  const [scanning, setScanning] = useState(false)
  const [results, setResults] = useState(null)
  const [scanId, setScanId] = useState(null)
  const [expandedIssues, setExpandedIssues] = useState(new Set())
  const [progress, setProgress] = useState(0)
  const pollingIntervalRef = useRef(null)
  const progressIntervalRef = useRef(null)

  useEffect(() => {
    return () => {
      if (pollingIntervalRef.current) {
        clearInterval(pollingIntervalRef.current)
      }
      if (progressIntervalRef.current) {
        clearInterval(progressIntervalRef.current)
      }
    }
  }, [])

  const startProgressAnimation = () => {
    setProgress(0)
    if (progressIntervalRef.current) {
      clearInterval(progressIntervalRef.current)
    }
    
    progressIntervalRef.current = setInterval(() => {
      setProgress(prev => {
        if (prev >= 95) return prev
        const increment = prev < 30 ? 2 : prev < 60 ? 1.5 : prev < 80 ? 1 : 0.5
        return Math.min(prev + increment, 95)
      })
    }, 1000)
  }

  const handleScan = async (e) => {
    e.preventDefault()
    if (!url) return

    if (pollingIntervalRef.current) {
      clearInterval(pollingIntervalRef.current)
    }
    if (progressIntervalRef.current) {
      clearInterval(progressIntervalRef.current)
    }

    setScanning(true)
    setResults(null)
    setProgress(0)
    
    try {
      const response = await axios.post('/api/public/scan', { url })
      toast.success('Scan started! Results will appear below in a few moments.')
      setScanId(response.data.scan_id)
      
      startProgressAnimation()
      pollForResults(response.data.scan_id)
    } catch (error) {
      toast.error('Failed to start scan. Please check the URL and try again.')
      setScanning(false)
      setProgress(0)
    }
  }

  const pollForResults = async (id) => {
    const maxAttempts = 300
    let attempts = 0

    const stopProgress = () => {
      if (progressIntervalRef.current) {
        clearInterval(progressIntervalRef.current)
        progressIntervalRef.current = null
      }
    }

    const checkResults = async () => {
      attempts++
      
      if (attempts > maxAttempts) {
        clearInterval(pollingIntervalRef.current)
        pollingIntervalRef.current = null
        stopProgress()
        setScanning(false)
        setProgress(0)
        toast.error('Scan is taking longer than expected. The site may be too large or complex.')
        return
      }

      try {
        const response = await axios.get(`/api/public/results/${id}`)
        if (response.data.overall_score === -1) {
          clearInterval(pollingIntervalRef.current)
          pollingIntervalRef.current = null
          stopProgress()
          setScanning(false)
          setProgress(0)
          toast.error('Scan failed. Please try again or contact support.')
        } else if (response.data.overall_score > 0 || response.data.pages_scanned > 0) {
          clearInterval(pollingIntervalRef.current)
          pollingIntervalRef.current = null
          stopProgress()
          setProgress(100)
          setResults(response.data)
          setScanning(false)
          toast.success('Scan completed!')
        }
      } catch (error) {
      }
    }

    checkResults()

    pollingIntervalRef.current = setInterval(checkResults, 2000)
  }

  const getGradeColor = (score) => {
    if (score >= 90) return 'text-green-600'
    if (score >= 80) return 'text-blue-600'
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

  const toggleIssue = (issueKey) => {
    const newExpanded = new Set(expandedIssues)
    if (newExpanded.has(issueKey)) {
      newExpanded.delete(issueKey)
    } else {
      newExpanded.add(issueKey)
    }
    setExpandedIssues(newExpanded)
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

  const issuesByPage = useMemo(() => {
    if (!results?.audit_results) return []
    
    const pages = {}
    results.audit_results.forEach(issue => {
      const pageUrl = issue.page_url || 'Site-Wide Issues'
      if (!pages[pageUrl]) {
        pages[pageUrl] = {
          url: pageUrl,
          issues: [],
          errorCount: 0,
          warningCount: 0
        }
      }
      pages[pageUrl].issues.push({
        category: issue.category,
        check_name: issue.check_name,
        status: issue.status,
        severity: issue.severity,
        details: issue.details,
        image_src: issue.image_src || null
      })
      if (issue.status === 'fail') {
        pages[pageUrl].errorCount++
      } else if (issue.status === 'warning') {
        pages[pageUrl].warningCount++
      }
    })
    
    const getPageName = (url) => {
      if (url === 'Site-Wide Issues') return url
      try {
        const parsed = new URL(url)
        const path = parsed.pathname
        if (path === '/' || path === '') return 'Home'
        const segments = path.split('/').filter(Boolean)
        return segments[segments.length - 1].replace(/-/g, ' ').replace(/\b\w/g, l => l.toUpperCase())
      } catch {
        return url
      }
    }
    
    return Object.values(pages)
      .map(page => ({
        ...page,
        pageName: getPageName(page.url),
        issues: page.issues.sort((a, b) => {
          const severityOrder = { critical: 0, high: 1, medium: 2, low: 3 }
          return (severityOrder[a.severity] || 999) - (severityOrder[b.severity] || 999)
        })
      }))
      .sort((a, b) => {
        if (a.url === 'Site-Wide Issues') return -1
        if (b.url === 'Site-Wide Issues') return 1
        if (a.pageName === 'Home') return -1
        if (b.pageName === 'Home') return 1
        return b.errorCount - a.errorCount
      })
  }, [results])

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-500 to-purple-600">
      <div className="container mx-auto px-4 py-8">
        <div className="max-w-4xl mx-auto">
          <div className="text-center mb-8 text-white">
            <h1 className="text-4xl font-bold mb-2">WebQA Automator</h1>
            <p className="text-xl">Free Website Quality Analysis</p>
            <p className="text-sm mt-2 opacity-90">Test any website for SEO, Accessibility, Performance & more!</p>
          </div>

          <div className="bg-white rounded-lg shadow-xl p-8 mb-6">
            <h2 className="text-2xl font-semibold mb-4">Scan a Website</h2>
            <form onSubmit={handleScan} className="space-y-4">
              <div>
                <input
                  type="url"
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  placeholder="Enter website URL (e.g., https://example.com)"
                  className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent text-lg"
                  required
                />
              </div>
              <button
                type="submit"
                disabled={scanning}
                className="w-full bg-blue-600 text-white py-3 px-6 rounded-lg hover:bg-blue-700 transition-colors disabled:opacity-50 text-lg font-semibold"
              >
                {scanning ? 'Scanning... This may take 2-5 minutes' : 'Start Free QA Scan'}
              </button>
            </form>
          </div>

          {scanning && (
            <div className="bg-white rounded-lg shadow-xl p-8 mb-6">
              <div className="text-center">
                <h3 className="text-xl font-semibold mb-4">Scanning your website...</h3>
                <div className="w-full bg-gray-200 rounded-full h-6 mb-4 overflow-hidden">
                  <div 
                    className="bg-blue-600 h-6 rounded-full transition-all duration-500 ease-out flex items-center justify-center"
                    style={{ width: `${Math.max(progress, 5)}%` }}
                  >
                    <span className="text-white text-sm font-semibold">
                      {Math.round(progress)}%
                    </span>
                  </div>
                </div>
                <p className="text-gray-600">We're crawling pages and analyzing quality metrics. This usually takes 2-5 minutes.</p>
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
                    <div className="text-4xl font-bold text-blue-600">{results.pages_scanned}</div>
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

                <div className="mb-6">
                  <button
                    onClick={handleDownloadErrorsReport}
                    className="w-full bg-red-600 text-white py-3 px-6 rounded-lg hover:bg-red-700 transition-colors font-semibold flex items-center justify-center gap-2"
                  >
                    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                    </svg>
                    Download Complete Error Report (PDF)
                  </button>
                  <p className="text-sm text-gray-500 text-center mt-2">
                    Get a detailed PDF with all {results.issues_found} errors, organized by category with exact URLs
                  </p>
                </div>

                {issuesByPage.length > 0 && (
                  <div>
                    <h3 className="text-lg font-semibold mb-4">Issues by Page ({issuesByPage.length} pages with issues)</h3>
                    <div className="space-y-3">
                      {issuesByPage.map((page) => {
                        const isExpanded = expandedIssues.has(page.url)
                        return (
                          <div key={page.url} className="border border-gray-200 rounded-lg overflow-hidden">
                            <div 
                              className="bg-white hover:bg-gray-50 p-4 cursor-pointer"
                              onClick={() => toggleIssue(page.url)}
                            >
                              <div className="flex items-center gap-4">
                                <div className="flex-shrink-0">
                                  <svg 
                                    className={`w-5 h-5 transition-transform ${isExpanded ? 'rotate-90' : ''}`} 
                                    fill="currentColor" 
                                    viewBox="0 0 20 20"
                                  >
                                    <path fillRule="evenodd" d="M7.293 14.707a1 1 0 010-1.414L10.586 10 7.293 6.707a1 1 0 011.414-1.414l4 4a1 1 0 010 1.414l-4 4a1 1 0 01-1.414 0z" clipRule="evenodd" />
                                  </svg>
                                </div>
                                <div className="flex-1">
                                  <div className="font-semibold text-gray-900 text-lg">{page.pageName}</div>
                                  {page.url !== 'Site-Wide Issues' && (
                                    <a 
                                      href={page.url} 
                                      target="_blank" 
                                      rel="noopener noreferrer"
                                      className="text-blue-600 hover:text-blue-800 text-sm break-all"
                                      onClick={(e) => e.stopPropagation()}
                                    >
                                      {page.url}
                                    </a>
                                  )}
                                </div>
                                <div className="flex-shrink-0 flex items-center gap-3">
                                  {page.errorCount > 0 && (
                                    <div className="bg-red-100 text-red-800 px-3 py-1 rounded-full text-sm font-semibold">
                                      {page.errorCount} error{page.errorCount !== 1 ? 's' : ''}
                                    </div>
                                  )}
                                  {page.warningCount > 0 && (
                                    <div className="bg-yellow-100 text-yellow-800 px-3 py-1 rounded-full text-sm font-semibold">
                                      {page.warningCount} warning{page.warningCount !== 1 ? 's' : ''}
                                    </div>
                                  )}
                                </div>
                              </div>
                            </div>
                            
                            {isExpanded && (
                              <div className="bg-gray-50 border-t border-gray-200 p-4">
                                <div className="space-y-2 max-h-96 overflow-y-auto">
                                  {page.issues.map((issue, idx) => (
                                    <div key={idx} className="bg-white p-3 rounded border border-gray-200">
                                      <div className="flex items-start gap-3">
                                        <div className="flex-1">
                                          <div className="flex items-center gap-2 mb-1 flex-wrap">
                                            <span className="text-sm font-semibold text-gray-700">{issue.category}</span>
                                            <span className={`px-2 py-0.5 text-xs font-semibold rounded ${
                                              issue.severity === 'critical' ? 'bg-red-100 text-red-800' :
                                              issue.severity === 'high' ? 'bg-orange-100 text-orange-800' :
                                              issue.severity === 'medium' ? 'bg-yellow-100 text-yellow-800' :
                                              'bg-gray-100 text-gray-800'
                                            }`}>
                                              {issue.severity}
                                            </span>
                                            <span className={`px-2 py-0.5 text-xs font-semibold rounded-full ${getStatusColor(issue.status)}`}>
                                              {issue.status}
                                            </span>
                                          </div>
                                          <div className="font-medium text-gray-900">{issue.check_name}</div>
                                          {issue.details && (
                                            <div className="text-sm text-gray-600 mt-1">{issue.details}</div>
                                          )}
                                        </div>
                                        {issue.image_src && (
                                          <div className="flex-shrink-0">
                                            <a href={issue.image_src} target="_blank" rel="noopener noreferrer">
                                              <img 
                                                src={issue.image_src} 
                                                alt="Issue reference" 
                                                className="w-16 h-16 object-cover rounded border border-gray-300 hover:border-blue-500 transition-colors"
                                                onError={(e) => { e.target.style.display = 'none' }}
                                              />
                                            </a>
                                          </div>
                                        )}
                                      </div>
                                    </div>
                                  ))}
                                </div>
                              </div>
                            )}
                          </div>
                        )
                      })}
                    </div>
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
                  className="inline-block bg-blue-600 text-white py-2 px-6 rounded-lg hover:bg-blue-700 transition-colors"
                >
                  Create Free Account
                </a>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

export default PublicScanner
