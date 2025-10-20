import { useState } from 'react'
import { authAPI } from '../services/api'
import toast from 'react-hot-toast'

function Login({ setIsAuthenticated }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [isFirstUser, setIsFirstUser] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setLoading(true)

    try {
      let response
      
      if (isFirstUser) {
        response = await authAPI.initAdmin(email, password)
        toast.success('Admin account created! Please log in.')
        setIsFirstUser(false)
        setPassword('')
      } else {
        response = await authAPI.login(email, password)
        
        localStorage.setItem('token', response.data.access_token)
        localStorage.setItem('user', JSON.stringify(response.data.user))
        
        toast.success('Login successful!')
        setIsAuthenticated(true)
      }
    } catch (error) {
      if (error.response?.status === 401) {
        toast.error('Invalid credentials')
      } else if (error.response?.status === 400 && error.response?.data?.detail?.includes('Admin user already exists')) {
        toast.error('Admin already exists. Please login.')
        setIsFirstUser(false)
      } else {
        toast.error('Login failed. Try creating an admin account first.')
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-500 to-purple-600 flex items-center justify-center px-4">
      <div className="max-w-md w-full bg-white rounded-lg shadow-xl p-8">
        <div className="text-center mb-8">
          <h1 className="text-3xl font-bold text-gray-800">WebQA Automator</h1>
          <p className="text-gray-600 mt-2">Quality Assurance Platform</p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-6">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Email
            </label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              required
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Password
            </label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              required
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full bg-blue-600 text-white py-2 px-4 rounded-lg hover:bg-blue-700 transition-colors disabled:opacity-50"
          >
            {loading ? 'Processing...' : (isFirstUser ? 'Create Admin Account' : 'Login')}
          </button>
        </form>

        <div className="mt-6 text-center">
          <button
            onClick={() => setIsFirstUser(!isFirstUser)}
            className="text-sm text-blue-600 hover:text-blue-800"
          >
            {isFirstUser ? 'Back to Login' : 'First time? Create admin account'}
          </button>
        </div>
      </div>
    </div>
  )
}

export default Login
