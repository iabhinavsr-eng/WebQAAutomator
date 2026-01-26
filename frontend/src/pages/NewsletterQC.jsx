import { useState, useRef } from 'react'
import axios from 'axios'
import toast from 'react-hot-toast'

function NewsletterQC() {
  const [htmlContent, setHtmlContent] = useState('')
  const [analyzing, setAnalyzing] = useState(false)
  const [results, setResults] = useState(null)
  const [inputMethod, setInputMethod] = useState('image')
  const [uploadedImages, setUploadedImages] = useState([])
  const [isDragging, setIsDragging] = useState(false)
  const fileInputRef = useRef(null)
  const imageInputRef = useRef(null)

  const handleDragEnter = (e) => {
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(true)
  }

  const handleDragLeave = (e) => {
    e.preventDefault()
    e.stopPropagation()
    if (e.currentTarget.contains(e.relatedTarget)) return
    setIsDragging(false)
  }

  const handleDragOver = (e) => {
    e.preventDefault()
    e.stopPropagation()
  }

  const handleDrop = async (e) => {
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(false)

    const files = Array.from(e.dataTransfer.files || [])
    if (files.length === 0) return

    const validTypes = ['image/jpeg', 'image/png', 'image/gif', 'image/webp']
    const validFiles = files.filter(f => validTypes.includes(f.type))
    
    if (validFiles.length === 0) {
      toast.error('Please drop image files (JPEG, PNG, GIF, or WebP)')
      return
    }

    const remaining = 10 - uploadedImages.length
    if (remaining <= 0) {
      toast.error('Maximum 10 images allowed')
      return
    }

    const newImages = []
    for (const file of validFiles.slice(0, remaining)) {
      const reader = new FileReader()
      const imageData = await new Promise((resolve) => {
        reader.onload = (event) => {
          resolve({
            name: file.name,
            type: file.type,
            base64: event.target.result.split(',')[1],
            preview: event.target.result
          })
        }
        reader.readAsDataURL(file)
      })
      newImages.push(imageData)
    }

    setUploadedImages(prev => [...prev, ...newImages].slice(0, 10))
    toast.success(`${newImages.length} image(s) added`)
  }

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return

    if (!file.name.endsWith('.html') && !file.name.endsWith('.htm') && file.type !== 'text/html') {
      toast.error('Please upload an HTML file')
      return
    }

    const reader = new FileReader()
    reader.onload = (event) => {
      setHtmlContent(event.target.result)
      toast.success('Newsletter HTML loaded successfully')
    }
    reader.onerror = () => {
      toast.error('Failed to read file')
    }
    reader.readAsText(file)
  }

  const handleImageUpload = async (e) => {
    const files = Array.from(e.target.files || [])
    if (files.length === 0) return

    const validTypes = ['image/jpeg', 'image/png', 'image/gif', 'image/webp']
    const validFiles = files.filter(f => validTypes.includes(f.type))
    
    if (validFiles.length === 0) {
      toast.error('Please upload image files (JPEG, PNG, GIF, or WebP)')
      return
    }

    const newImages = []
    for (const file of validFiles.slice(0, 10)) {
      const reader = new FileReader()
      const imageData = await new Promise((resolve) => {
        reader.onload = (event) => {
          const base64 = event.target.result.split(',')[1]
          resolve({
            name: file.name,
            base64: base64,
            format: file.type.split('/')[1],
            preview: event.target.result
          })
        }
        reader.readAsDataURL(file)
      })
      newImages.push(imageData)
    }
    
    setUploadedImages(prev => [...prev, ...newImages].slice(0, 10))
    toast.success(`${newImages.length} image(s) added`)
  }

  const removeImage = (index) => {
    setUploadedImages(prev => prev.filter((_, i) => i !== index))
  }

  const handleAnalyze = async () => {
    if (inputMethod === 'image' && uploadedImages.length === 0) {
      toast.error('Please upload at least one image')
      return
    }
    if ((inputMethod === 'paste' || inputMethod === 'upload') && !htmlContent.trim()) {
      toast.error('Please provide newsletter HTML content')
      return
    }

    setAnalyzing(true)
    setResults(null)

    try {
      let requestData = {}
      
      if (inputMethod === 'image') {
        requestData = {
          html_content: '<html><body><p>Newsletter image analysis</p></body></html>',
          images: uploadedImages.map(img => ({
            base64: img.base64,
            format: img.format
          }))
        }
      } else {
        requestData = {
          html_content: htmlContent
        }
      }
      
      const response = await axios.post('/api/newsletter/analyze', requestData)
      setResults(response.data)
      toast.success('Newsletter analysis complete!')
    } catch (error) {
      console.error('Analysis error:', error)
      toast.error(error.response?.data?.detail || 'Failed to analyze newsletter')
    } finally {
      setAnalyzing(false)
    }
  }

  const getGradeColor = (grade) => {
    const colors = {
      'A': 'bg-green-500',
      'B': 'bg-blue-500',
      'C': 'bg-yellow-500',
      'D': 'bg-orange-500',
      'F': 'bg-red-500'
    }
    return colors[grade] || 'bg-gray-500'
  }

  const getScoreColor = (score) => {
    if (score >= 80) return 'text-green-600'
    if (score >= 60) return 'text-yellow-600'
    return 'text-red-600'
  }

  return (
    <div className="min-h-screen bg-gray-900">
      <header className="bg-gray-800 border-b border-gray-700 sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-4 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <a href="/" className="flex items-center gap-2 hover:opacity-80 transition-opacity">
                <div className="w-8 h-8 bg-orange-500 rounded-lg flex items-center justify-center">
                  <span className="text-white font-bold text-sm">QC</span>
                </div>
                <h1 className="text-xl font-bold text-white">Newsletter QC</h1>
              </a>
            </div>
            <a 
              href="/"
              className="text-gray-400 hover:text-white transition-colors text-sm"
            >
              Back to Website Scanner
            </a>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 py-8">
        <div className="mb-8">
          <h2 className="text-2xl font-bold text-white mb-2">Newsletter Quality Control</h2>
          <p className="text-gray-400">
            Analyze your newsletter for content quality, image-content matching, and best practices using AI.
          </p>
        </div>

        <div className="bg-gray-800 rounded-xl p-6 mb-8">
          <div className="flex gap-4 mb-4">
            <button
              onClick={() => setInputMethod('image')}
              className={`px-4 py-2 rounded-lg font-medium transition-colors ${
                inputMethod === 'image'
                  ? 'bg-orange-500 text-white'
                  : 'bg-gray-700 text-gray-300 hover:bg-gray-600'
              }`}
            >
              Upload Images
            </button>
            <button
              onClick={() => setInputMethod('paste')}
              className={`px-4 py-2 rounded-lg font-medium transition-colors ${
                inputMethod === 'paste'
                  ? 'bg-orange-500 text-white'
                  : 'bg-gray-700 text-gray-300 hover:bg-gray-600'
              }`}
            >
              Paste HTML
            </button>
            <button
              onClick={() => setInputMethod('upload')}
              className={`px-4 py-2 rounded-lg font-medium transition-colors ${
                inputMethod === 'upload'
                  ? 'bg-orange-500 text-white'
                  : 'bg-gray-700 text-gray-300 hover:bg-gray-600'
              }`}
            >
              Upload HTML
            </button>
          </div>

          {inputMethod === 'image' ? (
            <div className="space-y-4">
              <div 
                className={`border-2 border-dashed rounded-lg p-8 text-center transition-colors cursor-pointer ${
                  isDragging 
                    ? 'border-orange-500 bg-orange-500/10' 
                    : 'border-gray-600 hover:border-gray-500'
                }`}
                onDragEnter={handleDragEnter}
                onDragLeave={handleDragLeave}
                onDragOver={handleDragOver}
                onDrop={handleDrop}
                onClick={() => imageInputRef.current?.click()}
              >
                <input
                  ref={imageInputRef}
                  type="file"
                  accept="image/jpeg,image/png,image/gif,image/webp"
                  multiple
                  onChange={handleImageUpload}
                  className="hidden"
                />
                <div className="pointer-events-none">
                  <div className="text-4xl mb-3">{isDragging ? '📥' : '🖼️'}</div>
                  <p className="text-white font-medium mb-2">
                    {isDragging ? 'Drop images here' : 'Drag & drop images here'}
                  </p>
                  <p className="text-gray-400 text-sm">
                    or click to browse (JPEG, PNG, GIF, WebP)
                  </p>
                  <p className="text-gray-500 mt-1 text-xs">
                    Up to 10 images supported
                  </p>
                </div>
              </div>
              
              {uploadedImages.length > 0 && (
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  {uploadedImages.map((img, idx) => (
                    <div key={idx} className="relative group">
                      <img 
                        src={img.preview} 
                        alt={img.name}
                        className="w-full h-32 object-cover rounded-lg border border-gray-600"
                      />
                      <button
                        onClick={() => removeImage(idx)}
                        className="absolute top-2 right-2 bg-red-500 hover:bg-red-600 text-white w-6 h-6 rounded-full flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity"
                      >
                        ×
                      </button>
                      <p className="text-gray-400 text-xs mt-1 truncate">{img.name}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : inputMethod === 'paste' ? (
            <textarea
              value={htmlContent}
              onChange={(e) => setHtmlContent(e.target.value)}
              placeholder="Paste your newsletter HTML content here..."
              className="w-full h-64 bg-gray-700 border border-gray-600 rounded-lg px-4 py-3 text-white placeholder-gray-400 focus:outline-none focus:border-orange-500 font-mono text-sm resize-none"
            />
          ) : (
            <div className="border-2 border-dashed border-gray-600 rounded-lg p-8 text-center">
              <input
                ref={fileInputRef}
                type="file"
                accept=".html,.htm,text/html"
                onChange={handleFileUpload}
                className="hidden"
              />
              <button
                onClick={() => fileInputRef.current?.click()}
                className="bg-gray-700 hover:bg-gray-600 text-white px-6 py-3 rounded-lg font-medium transition-colors"
              >
                Choose HTML File
              </button>
              <p className="text-gray-400 mt-3 text-sm">
                Upload your newsletter HTML file (.html or .htm)
              </p>
              {htmlContent && (
                <p className="text-green-400 mt-2 text-sm">
                  File loaded ({htmlContent.length.toLocaleString()} characters)
                </p>
              )}
            </div>
          )}

          <button
            onClick={handleAnalyze}
            disabled={analyzing || (inputMethod === 'image' ? uploadedImages.length === 0 : !htmlContent.trim())}
            className={`mt-4 w-full py-3 rounded-lg font-semibold transition-colors ${
              analyzing || (inputMethod === 'image' ? uploadedImages.length === 0 : !htmlContent.trim())
                ? 'bg-gray-600 text-gray-400 cursor-not-allowed'
                : 'bg-orange-500 hover:bg-orange-600 text-white'
            }`}
          >
            {analyzing ? (
              <span className="flex items-center justify-center gap-2">
                <svg className="animate-spin h-5 w-5" viewBox="0 0 24 24">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                </svg>
                Analyzing Newsletter...
              </span>
            ) : (
              'Analyze Newsletter'
            )}
          </button>
        </div>

        {results && (
          <div className="space-y-6">
            <div className="bg-gray-800 rounded-xl p-6">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-xl font-bold text-white">Overall Score</h3>
                <div className="flex items-center gap-3">
                  <span className={`text-4xl font-bold ${getScoreColor(results.overall_score)}`}>
                    {results.overall_score}
                  </span>
                  <span className={`${getGradeColor(results.grade)} text-white text-2xl font-bold px-4 py-2 rounded-lg`}>
                    {results.grade}
                  </span>
                </div>
              </div>
              <p className="text-gray-300">{results.summary}</p>
            </div>

            <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-7 gap-3">
              <ScoreCard 
                title="Clarity" 
                score={results.content_quality?.clarity_score} 
              />
              <ScoreCard 
                title="Engagement" 
                score={results.content_quality?.engagement_score} 
              />
              <ScoreCard 
                title="Professionalism" 
                score={results.content_quality?.professionalism_score} 
              />
              <ScoreCard 
                title="Grammar" 
                score={results.content_quality?.spelling_grammar_score} 
              />
              <ScoreCard 
                title="CTA Effectiveness" 
                score={results.content_quality?.cta_effectiveness_score} 
              />
              <ScoreCard 
                title="Audience Fit" 
                score={results.content_quality?.audience_fit_score} 
              />
              <ScoreCard 
                title="Cohesion" 
                score={results.content_quality?.overall_cohesion_score} 
              />
            </div>

            {results.content_quality?.cta_text && (
              <div className="bg-gray-800 rounded-xl p-4">
                <div className="flex items-center gap-3">
                  <span className="text-gray-400">CTA Text:</span>
                  <span className="text-orange-400 font-medium">"{results.content_quality.cta_text}"</span>
                </div>
              </div>
            )}

            {results.image_analysis && results.image_analysis.length > 0 && (
              <div className="bg-gray-800 rounded-xl p-6">
                <h3 className="text-xl font-bold text-white mb-4">Image-Content Analysis</h3>
                <div className="space-y-4">
                  {results.image_analysis.map((img, idx) => (
                    <div key={idx} className="bg-gray-700 rounded-lg p-4">
                      <div className="flex items-center justify-between mb-2">
                        <span className="text-white font-medium">Image {img.image_index}</span>
                        {img.status === 'analyzed' ? (
                          <span className={`font-bold ${getScoreColor(img.content_match_score)}`}>
                            Match: {img.content_match_score}/100
                          </span>
                        ) : (
                          <span className="text-red-400 text-sm">{img.error || 'Analysis failed'}</span>
                        )}
                      </div>
                      {img.status === 'analyzed' && (
                        <>
                          <p className="text-gray-300 text-sm mb-2">{img.image_description}</p>
                          <div className="flex flex-wrap gap-2 mb-2">
                            <span className={`inline-block px-2 py-1 rounded text-xs ${
                              img.relevance === 'highly relevant' ? 'bg-green-600' :
                              img.relevance === 'somewhat relevant' ? 'bg-yellow-600' :
                              'bg-red-600'
                            }`}>
                              {img.relevance}
                            </span>
                            {img.engagement_boost_score !== undefined && (
                              <span className="inline-block px-2 py-1 rounded text-xs bg-gray-600">
                                Engagement: {img.engagement_boost_score}
                              </span>
                            )}
                            {img.text_image_synergy_score !== undefined && (
                              <span className="inline-block px-2 py-1 rounded text-xs bg-gray-600">
                                Synergy: {img.text_image_synergy_score}
                              </span>
                            )}
                          </div>
                          <p className="text-gray-400 text-sm">{img.recommendation}</p>
                        </>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div className="bg-gray-800 rounded-xl p-6">
                <h3 className="text-xl font-bold text-white mb-4">Layout Analysis</h3>
                <div className="space-y-3">
                  <div className="flex justify-between">
                    <span className="text-gray-400">Layout Score</span>
                    <span className={`font-bold ${getScoreColor(results.layout?.layout_score)}`}>
                      {results.layout?.layout_score}/100
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-400">Images</span>
                    <span className="text-white">{results.layout?.structure?.images || 0}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-400">Links</span>
                    <span className="text-white">{results.layout?.structure?.links || 0}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-400">Headings</span>
                    <span className="text-white">{results.layout?.structure?.headings || 0}</span>
                  </div>
                  {results.layout?.issues?.map((issue, idx) => (
                    <p key={idx} className="text-yellow-400 text-sm">{issue}</p>
                  ))}
                </div>
              </div>

              <div className="bg-gray-800 rounded-xl p-6">
                <h3 className="text-xl font-bold text-white mb-4">Call-to-Action Analysis</h3>
                <div className="space-y-3">
                  <div className="flex justify-between">
                    <span className="text-gray-400">CTA Score</span>
                    <span className={`font-bold ${getScoreColor(results.cta_analysis?.score)}`}>
                      {results.cta_analysis?.score}/100
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-400">CTAs Found</span>
                    <span className="text-white">{results.cta_analysis?.cta_count || 0}</span>
                  </div>
                  {results.cta_analysis?.cta_texts?.slice(0, 3).map((cta, idx) => (
                    <p key={idx} className="text-gray-300 text-sm bg-gray-700 px-3 py-1 rounded">
                      "{cta}"
                    </p>
                  ))}
                  {results.cta_analysis?.issues?.map((issue, idx) => (
                    <p key={idx} className="text-yellow-400 text-sm">{issue}</p>
                  ))}
                </div>
              </div>
            </div>

            {results.recommendations && results.recommendations.length > 0 && (
              <div className="bg-gray-800 rounded-xl p-6">
                <h3 className="text-xl font-bold text-white mb-4">Recommendations</h3>
                <ul className="space-y-2">
                  {results.recommendations.map((rec, idx) => (
                    <li key={idx} className="flex items-start gap-3 text-gray-300">
                      <span className="text-orange-500 mt-1">•</span>
                      <span>{rec}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div className="bg-gray-800 rounded-xl p-6">
              <h3 className="text-xl font-bold text-white mb-4">Accessibility</h3>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="text-center">
                  <span className={`text-3xl font-bold ${getScoreColor(results.accessibility?.score)}`}>
                    {results.accessibility?.score}
                  </span>
                  <p className="text-gray-400 text-sm">Score</p>
                </div>
                <div className="text-center">
                  <span className="text-3xl font-bold text-white">
                    {results.accessibility?.missing_alt_count || 0}
                  </span>
                  <p className="text-gray-400 text-sm">Missing Alt Text</p>
                </div>
                <div className="text-center">
                  <span className="text-3xl font-bold text-white">
                    {results.accessibility?.empty_links_count || 0}
                  </span>
                  <p className="text-gray-400 text-sm">Empty Links</p>
                </div>
              </div>
              {results.accessibility?.issues?.map((issue, idx) => (
                <p key={idx} className="text-yellow-400 text-sm mt-3">{issue}</p>
              ))}
            </div>
          </div>
        )}
      </main>
    </div>
  )
}

function ScoreCard({ title, score }) {
  const getScoreColor = (score) => {
    if (score >= 80) return 'text-green-500'
    if (score >= 60) return 'text-yellow-500'
    return 'text-red-500'
  }

  return (
    <div className="bg-gray-800 rounded-xl p-4">
      <p className="text-gray-400 text-sm mb-1">{title}</p>
      <p className={`text-2xl font-bold ${getScoreColor(score)}`}>
        {score ?? 'N/A'}
      </p>
    </div>
  )
}

export default NewsletterQC
