import { useState } from 'react'
import axios from 'axios'
import toast from 'react-hot-toast'

function PublicScanner() {
  const [url, setUrl] = useState('')
  const [scanning, setScanning] = useState(false)
  const [results, setResults] = useState(null)
  const [scanId, setScanId] = useState(null)

  const handleScan = async (e) => {
    e.preventDefault()
    if (!url) return

    setScanning(true)
    setResults(null)
    
    try {
      const response = await axios.post('/api/public/scan', { url })
      toast.success('Scan started! Results will appear below in a few moments.')
      setScanId(response.data.scan_id)
      
      // Poll for results
      pollForResults(response.data.scan_id)
    } catch (error) {
      toast.error('Failed to start scan. Please check the URL and try again.')
      setScanning(false)
    }
  }

  const pollForResults = async (id) => {
    const maxAttempts = 60
    let attempts = 0

    const interval = setInterval(async () => {
      attempts++
      
      if (attempts > maxAttempts) {
        clearInterval(interval)
        setScanning(false)
        toast.error('Scan is taking longer than expected. Please try again.')
        return
      }

      try {
        const response = await axios.get(`/api/public/results/${id}`)
        if (response.data.overall_score > 0 || response.data.pages_scanned > 0) {
          clearInterval(interval)
          setResults(response.data)
          setScanning(false)
          toast.success('Scan completed!')
        }
      } catch (error) {
        // Keep polling
      }
    }, 3000)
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
                <div className="animate-spin rounded-full h-16 w-16 border-b-2 border-blue-600 mx-auto mb-4"></div>
                <h3 className="text-xl font-semibold mb-2">Scanning your website...</h3>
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

                {results.audit_results && results.audit_results.length > 0 && (
                  <div>
                    <h3 className="text-lg font-semibold mb-4">Issues Detected (Top 50)</h3>
                    <div className="overflow-x-auto">
                      <table className="min-w-full divide-y divide-gray-200">
                        <thead className="bg-gray-50">
                          <tr>
                            <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Category</th>
                            <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Issue</th>
                            <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Page URL</th>
                            <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Status</th>
                            <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Severity</th>
                          </tr>
                        </thead>
                        <tbody className="bg-white divide-y divide-gray-200">
                          {results.audit_results.slice(0, 50).map((result, idx) => (
                            <tr key={idx} className="hover:bg-gray-50">
                              <td className="px-4 py-3 text-sm text-gray-900">{result.category}</td>
                              <td className="px-4 py-3 text-sm text-gray-900">
                                <div className="font-medium">{result.check_name}</div>
                                {result.details && (
                                  <div className="text-xs text-gray-600 mt-1">{result.details}</div>
                                )}
                              </td>
                              <td className="px-4 py-3 text-sm">
                                {result.page_url ? (
                                  <a 
                                    href={result.page_url} 
                                    target="_blank" 
                                    rel="noopener noreferrer"
                                    className="text-blue-600 hover:text-blue-800 underline break-all"
                                  >
                                    {result.page_url.length > 50 ? result.page_url.substring(0, 50) + '...' : result.page_url}
                                  </a>
                                ) : (
                                  <span className="text-gray-400 text-xs">All pages</span>
                                )}
                              </td>
                              <td className="px-4 py-3">
                                <span className={`px-2 py-1 text-xs font-semibold rounded-full ${getStatusColor(result.status)}`}>
                                  {result.status}
                                </span>
                              </td>
                              <td className="px-4 py-3">
                                <span className={`px-2 py-1 text-xs font-semibold rounded ${
                                  result.severity === 'critical' ? 'bg-red-100 text-red-800' :
                                  result.severity === 'high' ? 'bg-orange-100 text-orange-800' :
                                  result.severity === 'medium' ? 'bg-yellow-100 text-yellow-800' :
                                  'bg-gray-100 text-gray-800'
                                }`}>
                                  {result.severity}
                                </span>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    {results.audit_results.length > 50 && (
                      <p className="text-sm text-gray-600 mt-4 text-center">
                        Showing top 50 of {results.audit_results.length} issues. Create an account to see all results and download detailed PDF reports.
                      </p>
                    )}
                  </div>
                )}
              </div>

              <div className="bg-white rounded-lg shadow-xl p-8 text-center">
                <h3 className="text-xl font-semibold mb-2">Want More Features?</h3>
                <p className="text-gray-600 mb-4">
                  Create a free account to access PDF reports, historical tracking, and advanced analytics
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
