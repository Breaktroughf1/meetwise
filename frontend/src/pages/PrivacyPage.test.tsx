import { screen } from '@testing-library/react'
import { beforeEach, expect, test, vi } from 'vitest'
import { PrivacyPage } from './PrivacyPage'
import { renderApp } from '../test/render'

const getHealth = vi.fn()
vi.mock('../lib/api', async (orig) => ({
  ...(await orig<typeof import('../lib/api')>()),
  getHealth: () => getHealth(),
}))

beforeEach(() => vi.clearAllMocks())

test('paid tier: says content is not used for training', async () => {
  getHealth.mockResolvedValue({ status: 'ok', version: 't', llm_tier: 'paid' })
  renderApp(<PrivacyPage />, '/privacy')
  expect(await screen.findByText(/never used for model training/)).toBeInTheDocument()
})

test('free tier (AI-03): says Google may use the content, never the paid promise', async () => {
  getHealth.mockResolvedValue({ status: 'ok', version: 't', llm_tier: 'free' })
  renderApp(<PrivacyPage />, '/privacy')
  expect(await screen.findByText(/Google may use this content/)).toBeInTheDocument()
  expect(screen.queryByText(/never used for model training/)).not.toBeInTheDocument()
})
