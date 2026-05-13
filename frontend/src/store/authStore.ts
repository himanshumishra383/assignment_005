import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import api from '../services/api'
import { BASE_URL } from '../config/api'
import type { User } from '../types'

interface AuthState {
  user: User | null
  token: string | null
  isLoading: boolean
  login: (email: string, password: string) => Promise<void>
  register: (email: string, password: string, fullName: string) => Promise<void>
  loginWithGoogle: () => void
  logout: () => void
  loadUser: () => Promise<void>
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      token: null,
      isLoading: false,

      login: async (email, password) => {
        set({ isLoading: true })
        const form = new URLSearchParams()
        form.append('username', email)
        form.append('password', password)
        const resp = await api.post('/api/v1/auth/login', form, {
          headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        })
        const { access_token } = resp.data
        localStorage.setItem('token', access_token)
        set({ token: access_token, isLoading: false })
        await get().loadUser()
      },

      register: async (email, password, fullName) => {
        set({ isLoading: true })
        const resp = await api.post('/api/v1/auth/register', {
          email,
          password,
          full_name: fullName,
        })
        const { access_token, user } = resp.data
        localStorage.setItem('token', access_token)
        set({ token: access_token, user, isLoading: false })
      },

      loginWithGoogle: () => {
        window.location.href = `${BASE_URL}/api/v1/auth/google`
      },

      logout: () => {
        localStorage.removeItem('token')
        set({ user: null, token: null })
        window.location.href = '/login'
      },

      loadUser: async () => {
        const token = get().token || localStorage.getItem('token')
        if (!token) return
        set({ isLoading: true })
        try {
          const resp = await api.get('/api/v1/auth/me')
          set({ user: resp.data, token, isLoading: false })
        } catch {
          set({ user: null, token: null, isLoading: false })
          localStorage.removeItem('token')
        }
      },
    }),
    { name: 'auth-storage', partialize: (s) => ({ token: s.token }) }
  )
)
