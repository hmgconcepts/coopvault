import { create } from 'zustand'
import { authAPI } from '../lib/api'

export const useAuthStore = create((set, get) => ({
  user: null,
  role: localStorage.getItem('role') || null,
  memberId: localStorage.getItem('member_id') || null,
  isAuthenticated: !!localStorage.getItem('access_token'),
  isLoading: false,

  login: async (email, password) => {
    set({ isLoading: true })
    try {
      const { data } = await authAPI.login({ username: email, password })
      localStorage.setItem('access_token', data.access_token)
      localStorage.setItem('refresh_token', data.refresh_token)
      localStorage.setItem('role', data.role)
      if (data.member_id) localStorage.setItem('member_id', data.member_id)

      const me = await authAPI.me()
      set({
        user: me.data,
        role: data.role,
        memberId: data.member_id,
        isAuthenticated: true,
        isLoading: false,
      })
      return { success: true, role: data.role }
    } catch (err) {
      set({ isLoading: false })
      throw err
    }
  },

  logout: () => {
    localStorage.clear()
    set({ user: null, role: null, memberId: null, isAuthenticated: false })
  },

  isAdmin: () => {
    const role = get().role
    return ['super_admin', 'treasurer', 'loan_officer', 'secretary', 'auditor'].includes(role)
  },
}))
