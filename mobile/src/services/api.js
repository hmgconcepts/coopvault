// mobile/src/services/api.js
// Axios client for CoopVault mobile app

import axios from 'axios';
import * as SecureStore from 'expo-secure-store';

const BASE_URL = 'https://coopvault-api.onrender.com/api/v1';
// For local dev: const BASE_URL = 'http://192.168.1.x:8000/api/v1';

const api = axios.create({
  baseURL: BASE_URL,
  timeout: 15000,
  headers: { 'Content-Type': 'application/json' },
});

// Attach token
api.interceptors.request.use(async (config) => {
  const token = await SecureStore.getItemAsync('access_token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// Auto-refresh on 401
api.interceptors.response.use(
  (res) => res,
  async (err) => {
    const original = err.config;
    if (err.response?.status === 401 && !original._retry) {
      original._retry = true;
      const refresh = await SecureStore.getItemAsync('refresh_token');
      if (refresh) {
        try {
          const { data } = await axios.post(`${BASE_URL}/auth/refresh`, { refresh_token: refresh });
          await SecureStore.setItemAsync('access_token',  data.access_token);
          await SecureStore.setItemAsync('refresh_token', data.refresh_token);
          original.headers.Authorization = `Bearer ${data.access_token}`;
          return api(original);
        } catch {
          await SecureStore.deleteItemAsync('access_token');
          await SecureStore.deleteItemAsync('refresh_token');
          // Navigate to login — handle in app
        }
      }
    }
    return Promise.reject(err);
  }
);

export default api;

// ── Auth ──────────────────────────────────────────────────────────────────────
export const authAPI = {
  login:          (email, password) => api.post('/auth/login', new URLSearchParams({ username: email, password })),
  me:             ()                => api.get('/auth/me'),
  changePassword: (d)               => api.post('/auth/change-password', d),
  setup2FA:       ()                => api.post('/auth/2fa/setup'),
  verify2FA:      (code)            => api.post('/auth/2fa/verify', { code }),
  validate2FA:    (code)            => api.post('/auth/2fa/validate', { code }),
  disable2FA:     (d)               => api.post('/auth/2fa/disable', d),
};

// ── Member ────────────────────────────────────────────────────────────────────
export const memberAPI = {
  me:           () => api.get('/members/me'),
  update:       (d) => api.patch('/members/me', d),
};

// ── Savings ───────────────────────────────────────────────────────────────────
export const savingsAPI = {
  account:      (id) => api.get(`/savings/account/${id}`),
  transactions: (id, params) => api.get(`/savings/transactions/${id}`, { params }),
};

// ── Loans ─────────────────────────────────────────────────────────────────────
export const loansAPI = {
  products:    ()        => api.get('/loans/products'),
  apply:       (d)       => api.post('/loans/apply', d),
  memberLoans: (id)      => api.get(`/loans/member/${id}`),
  calculate:   (d)       => api.post('/calculator', d),
};

// ── Dashboard ─────────────────────────────────────────────────────────────────
export const dashboardAPI = {
  member: () => api.get('/dashboard/member'),
};

// ── Payments (Phase 5) ────────────────────────────────────────────────────────
export const paymentsAPI = {
  initiate: (d)    => api.post('/payments/initiate', d),
  history:  (id)   => api.get(`/payments/history/${id}`),
};

// ── Notifications ─────────────────────────────────────────────────────────────
export const notificationsAPI = {
  list:     (p) => api.get('/notifications', { params: p }),
  markRead: (id) => api.post(`/notifications/${id}/read`),
};

// ── Analytics ─────────────────────────────────────────────────────────────────
export const analyticsAPI = {
  memberOverview: () => api.get('/analytics/member/overview'),
  trajectory:     (id) => api.get(`/ml/trajectory/${id}`),
};

// ── Referrals ─────────────────────────────────────────────────────────────────
export const referralsAPI = {
  myCode:     ()    => api.get('/referrals/my-code'),
  myReferrals: ()   => api.get('/referrals/my-referrals'),
  leaderboard: ()   => api.get('/referrals/leaderboard'),
};

// ── Welfare ───────────────────────────────────────────────────────────────────
export const welfareAPI = {
  summary: ()   => api.get('/welfare/summary'),
  submit:  (d)  => api.post('/welfare/requests', d),
};

// ── Elections ─────────────────────────────────────────────────────────────────
export const electionsAPI = {
  list:     ()    => api.get('/elections'),
  results:  (id)  => api.get(`/elections/${id}/results`),
  vote:     (id, d) => api.post(`/elections/${id}/vote`, d),
};

// ── Withdrawals ───────────────────────────────────────────────────────────────
export const withdrawalsAPI = {
  request: (d) => api.post('/withdrawals', d),
};

// ── Guarantor ─────────────────────────────────────────────────────────────────
export const guarantorAPI = {
  myGuarantees: () => api.get('/guarantor/my-guarantees'),
  accept:       (id) => api.post(`/guarantor/guarantee/${id}/accept`),
  decline:      (id) => api.post(`/guarantor/guarantee/${id}/decline`),
};

// ── WebSocket ─────────────────────────────────────────────────────────────────
export const createWebSocket = (userId, token) => {
  const wsUrl = BASE_URL
    .replace('https://', 'wss://')
    .replace('http://',  'ws://')
    .replace('/api/v1',  '');
  return new WebSocket(`${wsUrl}/ws/${userId}?token=${token}`);
};
