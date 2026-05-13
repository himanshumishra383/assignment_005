import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'

vi.mock('react-router-dom', () => ({
  Navigate: ({ to }: { to: string }) => <div data-testid="navigate" data-to={to} />,
}))

vi.mock('../store/authStore', () => ({
  useAuthStore: vi.fn(),
}))

import { useAuthStore } from '../store/authStore'
import ProtectedRoute from '../components/layout/ProtectedRoute'

const mockUseAuthStore = useAuthStore as unknown as ReturnType<typeof vi.fn>

describe('ProtectedRoute', () => {
  it('redirects to /login when no token', () => {
    mockUseAuthStore.mockReturnValue({
      token: null,
      user: null,
      isLoading: false,
      loadUser: vi.fn(),
    })
    render(<ProtectedRoute><div>child</div></ProtectedRoute>)
    const nav = screen.getByTestId('navigate')
    expect(nav).toBeInTheDocument()
    expect(nav.getAttribute('data-to')).toBe('/login')
  })

  it('shows spinner when loading with token but no user', () => {
    mockUseAuthStore.mockReturnValue({
      token: 'mytoken',
      user: null,
      isLoading: true,
      loadUser: vi.fn(),
    })
    const { container } = render(<ProtectedRoute><div>child</div></ProtectedRoute>)
    expect(container.querySelector('.animate-spin')).toBeInTheDocument()
  })

  it('renders children when authenticated', () => {
    mockUseAuthStore.mockReturnValue({
      token: 'mytoken',
      user: { id: '1', email: 'a@b.com', full_name: 'A', created_at: '', is_active: true },
      isLoading: false,
      loadUser: vi.fn(),
    })
    render(<ProtectedRoute><div>protected content</div></ProtectedRoute>)
    expect(screen.getByText('protected content')).toBeInTheDocument()
  })

  it('calls loadUser when token exists but no user yet', () => {
    const mockLoadUser = vi.fn()
    mockUseAuthStore.mockReturnValue({
      token: 'mytoken',
      user: null,
      isLoading: false,
      loadUser: mockLoadUser,
    })
    render(<ProtectedRoute><div>child</div></ProtectedRoute>)
    expect(mockLoadUser).toHaveBeenCalled()
  })
})
