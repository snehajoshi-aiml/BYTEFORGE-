import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import AuthPanel from '../AuthPanel'
import SosVolunteerPanel from '../SosVolunteerPanel'

afterEach(() => {
  cleanup()
})

describe('AuthPanel (Login-First Split-Screen)', () => {
  it('renders split-screen hero and validates invalid email before submitting', () => {
    const onAuth = vi.fn()
    render(<AuthPanel onAuthenticated={onAuth} />)

    expect(screen.getByText('Coordinating Safety. Navigating Hope.')).toBeInTheDocument()

    fireEvent.change(screen.getByPlaceholderText('name@byteforge.demo'), {
      target: { value: 'invalid-email' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Sign In' }))

    expect(screen.getByRole('alert')).toHaveTextContent('Please enter a valid email address.')
    expect(onAuth).not.toHaveBeenCalled()
  })

  it('loads demo credentials when clicking a demo account pill', () => {
    render(<AuthPanel onAuthenticated={vi.fn()} />)

    fireEvent.click(screen.getByRole('button', { name: 'Coordinator' }))
    expect(screen.getByPlaceholderText('name@byteforge.demo')).toHaveValue(
      'coordinator@byteforge.demo'
    )
  })

  it('restricts public registration roles to citizen and rescue_volunteer', () => {
    render(<AuthPanel initialMode="register" onAuthenticated={vi.fn()} />)

    const roleSelect = screen.getByLabelText('Account Role')
    const options = Array.from(roleSelect.querySelectorAll('option')).map((o) => o.value)
    expect(options).toEqual(['citizen', 'rescue_volunteer'])
  })
})

describe('SosVolunteerPanel', () => {
  it('renders SOS requests and coordinator assignment controls', () => {
    render(
      <SosVolunteerPanel
        user={{ id: 2, email: 'coordinator@byteforge.demo', role: 'emergency_coordinator' }}
        sosRequests={[
          {
            id: 1,
            latitude: 15.3647,
            longitude: 75.124,
            headcount: 4,
            urgency: 'high',
            status: 'open',
            medical_needs: 'First aid',
          },
        ]}
        volunteers={[
          {
            id: 1,
            name: 'Ravi Patil',
            skills: 'Boat rescue',
            availability: 'available',
            task_status: 'idle',
            assigned_sos_id: null,
          },
        ]}
        isOffline={false}
      />
    )

    expect(screen.getByText(/SOS #1 · 4 people/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Assign' })).toBeInTheDocument()
  })
})
