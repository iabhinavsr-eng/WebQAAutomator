import { useState, useMemo, useEffect, useRef } from 'react'
import axios from 'axios'
import toast from 'react-hot-toast'

function PublicScanner() {
  const [url, setUrl] = useState('')
  const [scanning, setScanning] = useState(false)
  const [results, setResults] = useState(null)
  const [scanId, setScanId] = useState(null)
  const [selectedPage, setSelectedPage] = useState(null)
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
        const data = response.data
        
        if (data.status === 'failed' || data.overall_score === -1) {
          clearInterval(pollingIntervalRef.current)
          pollingIntervalRef.current = null
          stopProgress()
          setScanning(false)
          setProgress(0)
          toast.error('Scan failed. Please try again or contact support.')
        } else if (data.status === 'completed') {
          clearInterval(pollingIntervalRef.current)
          pollingIntervalRef.current = null
          stopProgress()
          setProgress(100)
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
        const hasIssues = page.issues.some(i => i.status === 'fail' || i.status === 'warning')
        return hasIssues
      }).map(page => ({
        ...page,
        issues: page.issues.filter(i => i.status === 'fail' || i.status === 'warning')
          .sort((a, b) => {
            const severityOrder = { critical: 0, high: 1, medium: 2, low: 3 }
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

  const PageIssueCard = ({ page, getStatusColor }) => {
    const [expanded, setExpanded] = useState(false)
    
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
              className="text-blue-600 hover:text-blue-800 text-sm underline block mb-4"
            >
              {page.url}
            </a>
            <div className="space-y-3">
              {page.issues.map((issue, idx) => (
                <div key={idx} className="bg-white p-3 rounded-lg border border-gray-200">
                  <div className="flex items-start gap-3">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-1 flex-wrap">
                        <span className="text-xs font-semibold text-gray-600">{issue.category}</span>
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
                      <div className="font-medium text-gray-900 text-sm">{issue.check_name}</div>
                      {issue.details && (
                        <div className="text-xs text-gray-600 mt-1">{issue.details}</div>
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
  }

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

                {groupedResults && (
                  <div>
                    <h3 className="text-lg font-semibold mb-4">Issues by Page</h3>
                    
                    {/* Main Navigation Pages */}
                    {groupedResults.main_nav.length > 0 && (
                      <div className="mb-6">
                        <button
                          onClick={() => toggleSection('main_nav')}
                          className="w-full flex items-center justify-between p-3 bg-blue-50 rounded-lg hover:bg-blue-100 transition-colors"
                        >
                          <div className="flex items-center gap-2">
                            <span className="font-semibold text-blue-800">Main Pages</span>
                            <span className="text-sm text-blue-600">({groupedResults.main_nav.length} pages with issues)</span>
                          </div>
                          <svg className={`w-5 h-5 text-blue-600 transition-transform ${expandedSections.main_nav ? 'rotate-180' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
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
