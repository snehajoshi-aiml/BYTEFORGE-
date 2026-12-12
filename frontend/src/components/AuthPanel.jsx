import { useState } from 'react'
import {
  forgotPassword,
  loginUser,
  registerUser,
} from '../api/client'

const DEMO_ACCOUNTS = [
  {
    label: 'Citizen',
    email: 'citizen@byteforge.demo',
    password: 'Citizen@123',
  },
  {
    label: 'Coordinator',
    email: 'coordinator@byteforge.demo',
    password: 'Coord@123',
  },
  {
    label: 'Shelter Admin',
    email: 'shelter@byteforge.demo',
    password: 'Shelter@123',
  },
  {
    label: 'Volunteer',
    email: 'volunteer@byteforge.demo',
    password: 'Volunteer@123',
  },
]

export default function AuthPanel({ initialMode = 'login', onModeChange, onAuthenticated }) {
  const [mode, setMode] = useState(initialMode) // 'login' | 'register' | 'forgot'
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [fullName, setFullName] = useState('')
  const [role, setRole] = useState('citizen')
  const [rememberMe, setRememberMe] = useState(true)
  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const switchMode = (nextMode) => {
    setMode(nextMode)
    setError('')
    setSuccess('')
    onModeChange?.(nextMode)
  }

  const validateEmail = (value) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim())

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setSuccess('')

    const normalizedEmail = email.trim().toLowerCase()
    if (!normalizedEmail) {
      setError('Email address is required.')
      return
    }
    if (!validateEmail(normalizedEmail)) {
      setError('Please enter a valid email address.')
      return
    }

    if (mode === 'forgot') {
      setSubmitting(true)
      try {
        const res = await forgotPassword(normalizedEmail)
        setSuccess(res.message || 'Password reset instructions logged (simulated).')
      } catch (err) {
        setError(err.message || 'Unable to process password reset request.')
      } finally {
        setSubmitting(false)
      }
      return
    }

    if (!password) {
      setError('Password is required.')
      return
    }
    if (password.length < 8) {
      setError('Password must be at least 8 characters.')
      return
    }

    if (mode === 'register') {
      if (!fullName.trim()) {
        setError('Full name is required.')
        return
      }
      if (password !== confirmPassword) {
        setError('Passwords do not match.')
        return
      }
    }

    setSubmitting(true)
    try {
      const response =
        mode === 'login'
          ? await loginUser({ email: normalizedEmail, password, remember_me: rememberMe })
          : await registerUser({
              email: normalizedEmail,
              password,
              confirm_password: confirmPassword,
              full_name: fullName.trim(),
              role,
            })
      setSuccess('Authentication successful. Loading command centre...')
      onAuthenticated(response, rememberMe)
    } catch (err) {
      setError(err.message || 'Authentication failed.')
    } finally {
      setSubmitting(false)
    }
  }

  const fillDemo = (account) => {
    switchMode('login')
    setEmail(account.email)
    setPassword(account.password)
    setSuccess(`Loaded ${account.label} demo credentials. Click Sign In to continue.`)
  }

  return (
    <div className="auth-page">
      <div className="auth-split-container">
        <section className="auth-hero-panel" aria-label="BYTEFORGE platform overview">
          <div className="auth-hero-top">
            <div className="brand-badge">BYTEFORGE</div>
            <span className="hero-region-tag">PS06 · Crisis Response Platform</span>
          </div>

          <h1 className="auth-hero-headline">Coordinating Safety. Navigating Hope.</h1>
          <p className="auth-hero-desc">
            Disaster Relief Shelter Coordination &amp; Flood-Safe Route Navigator. Real-time
            hazard verification, Dijkstra &amp; A* evacuation routing, and resilient offline
            synchronization.
          </p>

          <div className="auth-geospatial-visual" aria-hidden="true">
            <div className="geo-grid-overlay" />
            <div className="geo-node geo-node-1" />
            <div className="geo-node geo-node-2" />
            <div className="geo-node geo-node-3" />
            <div className="geo-route-line" />
          </div>

          <ul className="auth-highlights">
            <li>
              <strong>Real-Time Disaster Monitoring</strong>
              <span>Live WebSocket hazard verification and shelter capacity updates.</span>
            </li>
            <li>
              <strong>Intelligent Flood-Safe Routing</strong>
              <span>Dijkstra &amp; A* pathfinding that avoids verified blocked segments.</span>
            </li>
            <li>
              <strong>Shelter &amp; Emergency Coordination</strong>
              <span>Role-based command centre with SOS rescue and offline IndexedDB sync.</span>
            </li>
          </ul>
        </section>

        <section className="auth-card-panel" aria-label="Authentication form">
          <div className="auth-card">
            <div className="auth-card-header">
              <h2>
                {mode === 'login'
                  ? 'Command Centre Sign In'
                  : mode === 'register'
                    ? 'Create Citizen / Volunteer Account'
                    : 'Reset Account Password'}
              </h2>
              <p className="auth-subtitle">
                {mode === 'login'
                  ? 'Sign in with your BYTEFORGE credentials to access your role dashboard.'
                  : mode === 'register'
                    ? 'Public registration is available for Citizens and Rescue Volunteers.'
                    : 'Enter your registered email to request a simulated password reset.'}
              </p>
            </div>

            {error && (
              <div className="auth-alert error" role="alert">
                {error}
              </div>
            )}
            {success && (
              <div className="auth-alert success" role="status">
                {success}
              </div>
            )}

            <form onSubmit={handleSubmit} className="auth-form" noValidate>
              {mode === 'register' && (
                <label className="auth-field">
                  <span>Full Name</span>
                  <input
                    type="text"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="e.g. Asha Kulkarni"
                    autoComplete="name"
                    required
                  />
                </label>
              )}

              <label className="auth-field">
                <span>Email Address</span>
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@byteforge.demo"
                  autoComplete="email"
                  required
                />
              </label>

              {mode !== 'forgot' && (
                <label className="auth-field">
                  <span>Password</span>
                  <div className="password-input-wrap">
                    <input
                      type={showPassword ? 'text' : 'password'}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="Minimum 8 characters"
                      autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                      required
                    />
                    <button
                      type="button"
                      className="toggle-password-btn"
                      onClick={() => setShowPassword((prev) => !prev)}
                      aria-label={showPassword ? 'Hide password' : 'Show password'}
                    >
                      {showPassword ? 'Hide' : 'Show'}
                    </button>
                  </div>
                </label>
              )}

              {mode === 'register' && (
                <>
                  <label className="auth-field">
                    <span>Confirm Password</span>
                    <input
                      type={showPassword ? 'text' : 'password'}
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      placeholder="Re-enter password"
                      autoComplete="new-password"
                      required
                    />
                  </label>
                  <label className="auth-field">
                    <span>Account Role</span>
                    <select value={role} onChange={(e) => setRole(e.target.value)}>
                      <option value="citizen">Citizen</option>
                      <option value="rescue_volunteer">Rescue Volunteer</option>
                    </select>
                  </label>
                </>
              )}

              {mode === 'login' && (
                <div className="auth-row-between">
                  <label className="auth-checkbox">
                    <input
                      type="checkbox"
                      checked={rememberMe}
                      onChange={(e) => setRememberMe(e.target.checked)}
                    />
                    <span>Remember me</span>
                  </label>
                  <button
                    type="button"
                    className="auth-text-link"
                    onClick={() => switchMode('forgot')}
                  >
                    Forgot password?
                  </button>
                </div>
              )}

              <button type="submit" className="auth-submit-btn" disabled={submitting}>
                {submitting
                  ? 'Authenticating...'
                  : mode === 'login'
                    ? 'Sign In'
                    : mode === 'register'
                      ? 'Create Account'
                      : 'Request Reset'}
              </button>
            </form>

            <div className="auth-switch-footer">
              {mode === 'login' ? (
                <span>
                  New to BYTEFORGE?{' '}
                  <button
                    type="button"
                    className="auth-text-link"
                    onClick={() => switchMode('register')}
                  >
                    Create Account
                  </button>
                </span>
              ) : (
                <span>
                  Already have an account?{' '}
                  <button
                    type="button"
                    className="auth-text-link"
                    onClick={() => switchMode('login')}
                  >
                    Back to Sign In
                  </button>
                </span>
              )}
            </div>

            {mode === 'login' && (
              <div className="demo-accounts-box">
                <p className="demo-accounts-title">Quick-Fill Demo Accounts (Evaluation)</p>
                <div className="demo-account-pills">
                  {DEMO_ACCOUNTS.map((acc) => (
                    <button
                      key={acc.email}
                      type="button"
                      className="demo-pill-btn"
                      onClick={() => fillDemo(acc)}
                    >
                      {acc.label}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  )
}
