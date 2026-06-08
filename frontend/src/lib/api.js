import axios from 'axios'

const api = axios.create({ baseURL: '/api/v1', headers: { 'Content-Type': 'application/json' } })

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (res) => res,
  async (err) => {
    const original = err.config
    if (err.response?.status === 401 && !original._retry) {
      original._retry = true
      const refresh = localStorage.getItem('refresh_token')
      if (refresh) {
        try {
          const { data } = await axios.post('/api/v1/auth/refresh', { refresh_token: refresh })
          localStorage.setItem('access_token', data.access_token)
          localStorage.setItem('refresh_token', data.refresh_token)
          original.headers.Authorization = `Bearer ${data.access_token}`
          return api(original)
        } catch { localStorage.clear(); window.location.href = '/login' }
      }
    }
    return Promise.reject(err)
  }
)

export default api

export const authAPI = {
  login: (d) => api.post('/auth/login', new URLSearchParams(d)),
  me: () => api.get('/auth/me'),
  changePassword: (d) => api.post('/auth/change-password', d),
}
export const membersAPI = {
  list: (p) => api.get('/members', { params: p }),
  get: (id) => api.get(`/members/${id}`),
  create: (d) => api.post('/members', d),
  update: (id, d) => api.patch(`/members/${id}`, d),
  approve: (id) => api.post(`/members/${id}/approve`),
  updateStatus: (id, d) => api.patch(`/members/${id}/status`, d),
  me: () => api.get('/members/me'),
}
export const savingsAPI = {
  account: (id) => api.get(`/savings/account/${id}`),
  contribute: (d) => api.post('/savings/contribute', d),
  transactions: (id, p) => api.get(`/savings/transactions/${id}`, { params: p }),
  computeInterest: () => api.post('/savings/interest/compute'),
}
export const loansAPI = {
  products: () => api.get('/loans/products'),
  createProduct: (d) => api.post('/loans/products', d),
  apply: (d) => api.post('/loans/apply', d),
  approve: (id, d) => api.post(`/loans/${id}/approve`, d),
  reject: (id, d) => api.post(`/loans/${id}/reject`, d),
  disburse: (id) => api.post(`/loans/${id}/disburse`),
  repay: (id, d) => api.post(`/loans/${id}/repay`, d),
  memberLoans: (id) => api.get(`/loans/member/${id}`),
}
export const withdrawalsAPI = {
  request: (d) => api.post('/withdrawals', d),
  review: (id, d) => api.post(`/withdrawals/${id}/review`, d),
  list: (p) => api.get('/withdrawals', { params: p }),
}
export const dividendsAPI = {
  create: (d) => api.post('/dividends', d),
  post: (id) => api.post(`/dividends/${id}/post`),
  list: () => api.get('/dividends'),
}
export const dashboardAPI = {
  admin: () => api.get('/dashboard/admin'),
  member: () => api.get('/dashboard/member'),
}
export const notificationsAPI = {
  list: (p) => api.get('/notifications', { params: p }),
  markRead: (id) => api.post(`/notifications/${id}/read`),
}
export const importsAPI = {
  contributions: (file, params) => {
    const form = new FormData(); form.append('file', file)
    return api.post('/imports/contributions', form, { headers: { 'Content-Type': 'multipart/form-data' }, params })
  },
  members: (file) => {
    const form = new FormData(); form.append('file', file)
    return api.post('/imports/members', form, { headers: { 'Content-Type': 'multipart/form-data' } })
  },
  repayments: (file) => {
    const form = new FormData(); form.append('file', file)
    return api.post('/imports/repayments', form, { headers: { 'Content-Type': 'multipart/form-data' } })
  },
  downloadTemplate: (type) => api.get(`/imports/templates/${type}`, { responseType: 'blob' }),
}
export const analyticsAPI = {
  summary: () => api.get('/analytics/admin/summary'),
  savingsTrend: (months = 12) => api.get('/analytics/admin/savings-trend', { params: { months } }),
  loanActivity: (months = 12) => api.get('/analytics/admin/loan-activity', { params: { months } }),
  memberGrowth: (months = 12) => api.get('/analytics/admin/member-growth', { params: { months } }),
  loanPortfolio: () => api.get('/analytics/admin/loan-portfolio'),
  memberOverview: () => api.get('/analytics/member/overview'),
  riskModel: () => api.get('/analytics/ai/risk-model'),
  trainModel: () => api.post('/analytics/ai/train'),
  scoreApplication: (memberId, amount) =>
    api.post('/analytics/ai/score', null, { params: { member_id: memberId, loan_amount: amount } }),
}
export const settingsAPI = {
  get: () => api.get('/settings'),
  update: (d) => api.patch('/settings', d),
  users: () => api.get('/settings/users'),
  createUser: (d) => api.post('/settings/users', d),
  updateUserRole: (id, d) => api.patch(`/settings/users/${id}/role`, d),
  deactivateUser: (id) => api.delete(`/settings/users/${id}`),
}
export const auditAPI = {
  list: (p) => api.get('/audit-logs', { params: p }),
  export: () => api.get('/audit-logs/export.csv', { responseType: 'blob' }),
}
export const reportsAPI = {
  memberStatement: (memberId, start, end) =>
    api.get(`/reports/member/${memberId}/statement.pdf`, { params: { period_start: start, period_end: end }, responseType: 'blob' }),
  membersExcel: (status) =>
    api.get('/reports/members/export.xlsx', { params: status ? { status } : {}, responseType: 'blob' }),
}
export const downloadBlob = (blob, filename) => {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = filename; a.click()
  URL.revokeObjectURL(url)
}
