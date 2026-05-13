import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuthStore } from '../../store/authStore'
import toast from 'react-hot-toast'

export default function RegisterPage() {
  const [email, setEmail] = useState('')
  const [fullName, setFullName] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const { register, isLoading } = useAuthStore()
  const navigate = useNavigate()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (password !== confirm) {
      toast.error('Passwords do not match')
      return
    }
    try {
      await register(email, password, fullName)
      navigate('/')
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? 'Registration failed'
      toast.error(msg)
    }
  }

  return (
    <div className="min-h-screen bg-primary flex items-center justify-center p-4">
      <div className="bg-surface rounded-2xl p-8 w-full max-w-md space-y-6">
        <h1 className="text-2xl font-bold text-foreground text-center">Create account</h1>

        <form onSubmit={handleSubmit} className="space-y-4">
          {[
            { label: 'Full Name', value: fullName, set: setFullName, type: 'text', required: true },
            { label: 'Email', value: email, set: setEmail, type: 'email', required: true },
            { label: 'Password (min 8 chars)', value: password, set: setPassword, type: 'password', required: true, min: 8 },
            { label: 'Confirm Password', value: confirm, set: setConfirm, type: 'password', required: true },
          ].map(({ label, value, set, type, min }) => (
            <div key={label}>
              <label className="block text-sm text-foreground/60 mb-1">{label}</label>
              <input
                type={type}
                value={value}
                onChange={(e) => set(e.target.value)}
                required
                minLength={min}
                className="w-full bg-primary text-foreground rounded-lg px-3 py-2 text-sm outline-none focus:ring-1 focus:ring-accent"
              />
            </div>
          ))}
          <button
            type="submit"
            disabled={isLoading}
            className="w-full bg-accent text-white py-2 rounded-lg text-sm font-medium disabled:opacity-50"
          >
            {isLoading ? 'Creating...' : 'Create account'}
          </button>
        </form>

        <p className="text-center text-sm text-foreground/50">
          Have an account? <Link to="/login" className="text-accent hover:underline">Sign in</Link>
        </p>
      </div>
    </div>
  )
}
