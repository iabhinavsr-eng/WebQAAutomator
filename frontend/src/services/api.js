import axios from 'axios'

const API_BASE_URL = '/api'

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      localStorage.removeItem('token')
      localStorage.removeItem('user')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

export const authAPI = {
  login: (email, password) => api.post('/auth/login', { email, password }),
  initAdmin: (email, password) => api.post('/auth/init-admin', { email, password, role: 'admin' }),
}

export const sitesAPI = {
  getAllSites: () => api.get('/sites'),
  getSite: (siteId) => api.get(`/sites/${siteId}`),
  createSite: (url) => api.post('/sites', { url }),
  scanSite: (url, maxPages = 400) => api.post('/sites/scan', { url, max_pages: maxPages }),
  getSiteScans: (siteId) => api.get(`/sites/${siteId}/results`),
  getScanResults: (scanId) => api.get(`/sites/scans/${scanId}`),
}

export const reportsAPI = {
  downloadReport: (scanId) => {
    const token = localStorage.getItem('token')
    return axios.get(`${API_BASE_URL}/reports/${scanId}`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
      responseType: 'blob',
    })
  },
  downloadErrorsReport: (scanId) => {
    const token = localStorage.getItem('token')
    return axios.get(`${API_BASE_URL}/reports/errors/${scanId}`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
      responseType: 'blob',
    })
  },
  downloadBackup: (scanId) => {
    return axios.get(`${API_BASE_URL}/reports/backup/${scanId}`, {
      responseType: 'blob',
    })
  },
}

export default api
