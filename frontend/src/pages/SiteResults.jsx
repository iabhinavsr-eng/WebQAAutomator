import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { sitesAPI, reportsAPI } from '../services/api'
import toast from 'react-hot-toast'
import { PieChart, Pie, Cell, ResponsiveContainer, Legend, Tooltip } from 'recharts'

function SiteResults({ setIsAuthenticated }) {
  const { siteId } = useParams()
  const navigate = useNavigate()
  const [site, setSite] = useState(null)
  const [scans, setScans] = useState([])
  const [selectedScan, setSelectedScan] = useState(null)
  const [activeTab, setActiveTab] = useState('overview')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchSiteData()
  }, [siteId])

  const fetchSiteData = async () => {
    try {
      const [siteResponse, scansResponse] = await Promise.all([
        sitesAPI.getSite(siteId),
        sitesAPI.getSiteScans(siteId)
      ])

      setSite(siteResponse.data)
      setScans(scansResponse.data)

      if (scansResponse.data.length > 0) {
        const latestScan = scansResponse.data[0]
        const fullScan = await sitesAPI.getScanResults(latestScan.id)
        setSelectedScan(fullScan.data)
      }
    } catch (error) {
      toast.error('Failed to fetch site data')
    } finally {
      setLoading(false)
    }
  }

  const handleDownloadReport = async () => {
    if (!selectedScan) return

    try {
      const response = await reportsAPI.downloadReport(selectedScan.id)
      const url = window.URL.createObjectURL(new Blob([response.data]))
      const link = document.createElement('a')
      link.href = url
      link.setAttribute('download', `qa_report_${selectedScan.id}.pdf`)
      document.body.appendChild(link)
      link.click()
      link.remove()
      toast.success('Report downloaded!')
    } catch (error) {
      toast.error('Failed to download report')
    }
  }

  const handleDownloadErrorsReport = async () => {
    if (!selectedScan) return

    try {
      const response = await reportsAPI.downloadErrorsReport(selectedScan.id)
      const url = window.URL.createObjectURL(new Blob([response.data]))
      const link = document.createElement('a')
      link.href = url
      link.setAttribute('download', `errors_report_${selectedScan.id}.pdf`)
      document.body.appendChild(link)
      link.click()
      link.remove()
      toast.success('Error report downloaded!')
    } catch (error) {
      toast.error('Failed to download error report')
    }
  }

  const getCategoryData = () => {
    if (!selectedScan) return []

    return [
      { name: 'Development', value: selectedScan.development_score, color: '#3b82f6' },
      { name: 'Design', value: selectedScan.design_score, color: '#8b5cf6' },
      { name: 'Content', value: selectedScan.content_score, color: '#10b981' },
      { name: 'SEO', value: selectedScan.seo_score, color: '#f59e0b' },
      { name: 'Accessibility', value: selectedScan.accessibility_score, color: '#ef4444' },
      { name: 'Performance', value: selectedScan.performance_score, color: '#06b6d4' },
    ]
  }

  const getStatusColor = (status) => {
    const colors = {
      pass: 'bg-green-100 text-green-800',
      fail: 'bg-red-100 text-red-800',
      warning: 'bg-yellow-100 text-yellow-800',
    }
    return colors[status] || 'bg-gray-100 text-gray-800'
  }

  const filterResultsByCategory = (category) => {
    if (!selectedScan) return []
    return selectedScan.audit_results.filter(r => r.category === category)
  }

  if (loading) {
    return <div className="flex items-center justify-center min-h-screen">Loading...</div>
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <nav className="bg-white shadow-sm">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between h-16 items-center">
            <button
              onClick={() => navigate('/')}
              className="text-blue-600 hover:text-blue-800"
            >
              ← Back to Dashboard
            </button>
            <h1 className="text-2xl font-bold text-gray-900">Site Results</h1>
            <div></div>
          </div>
        </div>
      </nav>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {site && (
          <div className="bg-white rounded-lg shadow p-6 mb-6">
            <h2 className="text-xl font-semibold mb-2">{site.url}</h2>
            <div className="flex gap-6 text-sm text-gray-600">
              <span>Last Scanned: {site.last_scanned ? new Date(site.last_scanned).toLocaleString() : 'Never'}</span>
              <span>Status: {site.status.replace('_', ' ')}</span>
            </div>
          </div>
        )}

        {selectedScan && (
          <>
            <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-6">
              <div className="bg-white rounded-lg shadow p-6">
                <div className="text-sm text-gray-600 mb-1">Overall Score</div>
                <div className="text-3xl font-bold text-blue-600">{selectedScan.overall_score.toFixed(1)}</div>
                <div className="text-2xl font-semibold text-gray-700">{selectedScan.grade}</div>
              </div>

              <div className="bg-white rounded-lg shadow p-6">
                <div className="text-sm text-gray-600 mb-1">Pages Scanned</div>
                <div className="text-3xl font-bold text-gray-900">{selectedScan.pages_scanned}</div>
              </div>

              <div className="bg-white rounded-lg shadow p-6">
                <div className="text-sm text-gray-600 mb-1">Issues Found</div>
                <div className="text-3xl font-bold text-red-600">{selectedScan.issues_found}</div>
              </div>

              <div className="bg-white rounded-lg shadow p-6">
                <button
                  onClick={handleDownloadReport}
                  className="w-full bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700 transition-colors mb-3"
                >
                  Download PDF Report
                </button>
                <button
                  onClick={handleDownloadErrorsReport}
                  className="w-full bg-red-600 text-white px-4 py-2 rounded-lg hover:bg-red-700 transition-colors"
                >
                  Export Errors as PDF
                </button>
              </div>
            </div>

            <div className="bg-white rounded-lg shadow p-6 mb-6">
              <h3 className="text-lg font-semibold mb-4">Category Scores</h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={getCategoryData()}
                      cx="50%"
                      cy="50%"
                      labelLine={false}
                      label={({ name, value }) => `${name}: ${value.toFixed(0)}`}
                      outerRadius={80}
                      fill="#8884d8"
                      dataKey="value"
                    >
                      {getCategoryData().map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip />
                    <Legend />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-white rounded-lg shadow">
              <div className="border-b border-gray-200">
                <nav className="flex -mb-px">
                  {['overview', 'development', 'seo', 'content', 'accessibility', 'performance'].map((tab) => (
                    <button
                      key={tab}
                      onClick={() => setActiveTab(tab)}
                      className={`px-6 py-3 text-sm font-medium border-b-2 ${
                        activeTab === tab
                          ? 'border-blue-500 text-blue-600'
                          : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                      }`}
                    >
                      {tab.charAt(0).toUpperCase() + tab.slice(1)}
                    </button>
                  ))}
                </nav>
              </div>

              <div className="p-6">
                {activeTab === 'overview' ? (
                  <div className="space-y-4">
                    <h3 className="text-lg font-semibold">All Issues</h3>
                    <div className="overflow-x-auto">
                      <table className="min-w-full divide-y divide-gray-200">
                        <thead className="bg-gray-50">
                          <tr>
                            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Category</th>
                            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Check</th>
                            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Status</th>
                            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Severity</th>
                          </tr>
                        </thead>
                        <tbody className="bg-white divide-y divide-gray-200">
                          {selectedScan.audit_results.slice(0, 50).map((result) => (
                            <tr key={result.id}>
                              <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">{result.category}</td>
                              <td className="px-6 py-4 text-sm text-gray-900">{result.check_name}</td>
                              <td className="px-6 py-4 whitespace-nowrap">
                                <span className={`px-2 py-1 text-xs font-semibold rounded-full ${getStatusColor(result.status)}`}>
                                  {result.status}
                                </span>
                              </td>
                              <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">{result.severity}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                ) : (
                  <div className="space-y-4">
                    <h3 className="text-lg font-semibold capitalize">{activeTab} Issues</h3>
                    <div className="overflow-x-auto">
                      <table className="min-w-full divide-y divide-gray-200">
                        <thead className="bg-gray-50">
                          <tr>
                            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Check</th>
                            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Status</th>
                            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Severity</th>
                            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Details</th>
                          </tr>
                        </thead>
                        <tbody className="bg-white divide-y divide-gray-200">
                          {filterResultsByCategory(activeTab).map((result) => (
                            <tr key={result.id}>
                              <td className="px-6 py-4 text-sm text-gray-900">{result.check_name}</td>
                              <td className="px-6 py-4 whitespace-nowrap">
                                <span className={`px-2 py-1 text-xs font-semibold rounded-full ${getStatusColor(result.status)}`}>
                                  {result.status}
                                </span>
                              </td>
                              <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">{result.severity}</td>
                              <td className="px-6 py-4 text-sm text-gray-600">{result.details || '-'}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  )
}

export default SiteResults
