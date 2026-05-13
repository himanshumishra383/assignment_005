import { describe, it, expect, vi, beforeEach } from 'vitest'
import { useAuthStore } from '../store/authStore'

vi.mock('../services/api', () => ({
  default: {
    post: vi.fn(),
    get: vi.fn(),
    interceptors: {
      request: { use: vi.fn() },
      response: { use: vi.fn() },
    },
  },
}))

import api from '../services/api'
const mockApi = api as unknown as { post: ReturnType<typeof vi.fn>; get: ReturnType<typeof vi.fn> }

describe('authStore', () => {
  beforeEach(() => {
    localStorage.clear()
    useAuthStore.setState({ user: null, token: null, isLoading: false })
    vi.clearAllMocks()
  })

  it('login sets token in localStorage and store', async () => {
    mockApi.post.mockResolvedValueOnce({ data: { access_token: 'abc123', token_type: 'bearer' } })
    mockApi.get.mockResolvedValueOnce({ data: { id: '1', email: 'test@example.com', full_name: 'Test', created_at: '', is_active: true } })

    await useAuthStore.getState().login('test@example.com', 'password')
    expect(localStorage.getItem('token')).toBe('abc123')
    expect(useAuthStore.getState().token).toBe('abc123')
  })

  it('logout clears token', () => {
    localStorage.setItem('token', 'mytoken')
    useAuthStore.setState({ token: 'mytoken', user: { id: '1', email: 'x@x.com', full_name: 'X', created_at: '', is_active: true } })
    // Mock window.location.href assignment
    delete (window as unknown as { location: unknown }).location
    ;(window as unknown as { location: { href: string } }).location = { href: '' }

    useAuthStore.getState().logout()
    expect(localStorage.getItem('token')).toBeNull()
    expect(useAuthStore.getState().user).toBeNull()
  })

  it('loadUser populates user state', async () => {
    localStorage.setItem('token', 'mytoken')
    useAuthStore.setState({ token: 'mytoken' })
    const user = { id: '1', email: 'a@b.com', full_name: 'A B', created_at: '', is_active: true }
    mockApi.get.mockResolvedValueOnce({ data: user })

    await useAuthStore.getState().loadUser()
    expect(useAuthStore.getState().user?.email).toBe('a@b.com')
  })

  it('loadUser clears state on 401', async () => {
    localStorage.setItem('token', 'badtoken')
    useAuthStore.setState({ token: 'badtoken' })
    mockApi.get.mockRejectedValueOnce(new Error('401'))

    await useAuthStore.getState().loadUser()
    expect(useAuthStore.getState().user).toBeNull()
    expect(useAuthStore.getState().token).toBeNull()
  })

  it('register sets token and user from response', async () => {
    const user = { id: '2', email: 'new@e.com', full_name: 'New', created_at: '', is_active: true }
    mockApi.post.mockResolvedValueOnce({ data: { access_token: 'reg-token', user } })

    await useAuthStore.getState().register('new@e.com', 'securepass', 'New User')
    expect(localStorage.getItem('token')).toBe('reg-token')
    expect(useAuthStore.getState().token).toBe('reg-token')
    expect(useAuthStore.getState().user?.email).toBe('new@e.com')
  })

  it('loginWithGoogle redirects browser to google oauth endpoint', () => {
    delete (window as unknown as { location: unknown }).location
    ;(window as unknown as { location: { href: string } }).location = { href: '' }
    useAuthStore.getState().loginWithGoogle()
    expect((window as unknown as { location: { href: string } }).location.href).toContain('/auth/google')
  })
})
