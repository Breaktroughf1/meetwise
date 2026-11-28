import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { expect, test } from 'vitest'
import { AuthLayout } from '../features/auth/AuthLayout'
import { SOURCE_URL } from '../lib/legal'

test('sign-in pages link to the source code (AGPL-3.0 section 13)', () => {
  render(
    <MemoryRouter>
      <AuthLayout title="Sign in">
        <p>form</p>
      </AuthLayout>
    </MemoryRouter>,
  )
  const link = screen.getByRole('link', { name: 'Source code (AGPL-3.0)' })
  expect(link).toHaveAttribute('href', SOURCE_URL)
  expect(link).toHaveAttribute('rel', 'noopener noreferrer')
  expect(SOURCE_URL).toMatch(/^https:\/\//)
})
