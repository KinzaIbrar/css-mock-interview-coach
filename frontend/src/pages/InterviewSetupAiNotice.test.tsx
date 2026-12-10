import { screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import * as content from '@/api/content'
import * as authApi from '@/api/auth'
import type { Health, QuestionMeta } from '@/api/types'
import { renderApp } from '@/test/utils'
import InterviewSetup from './InterviewSetup'

vi.mock('@/api/content')
vi.mock('@/api/interviews')
vi.mock('@/api/auth')
const c = vi.mocked(content)
const a = vi.mocked(authApi)

const meta: QuestionMeta = {
  total: 16, tags: [], notice: 'Sample question bank.',
  subjects: [{ subject: 'English', count: 16, difficulties: { easy: 5, medium: 7, hard: 4 }, review_statuses: {}, topics: [{ topic: 'Grammar', count: 6 }] }],
}

const health = (over: Partial<Health> = {}): Health => ({
  status: 'ok', environment: 'development', ai_mode: 'gemini', ai_availability: null, ...over,
})

beforeEach(() => {
  vi.resetAllMocks()
  c.getQuestionMeta.mockResolvedValue(meta)
  Element.prototype.scrollIntoView = vi.fn()
})

const open = async () => {
  renderApp(<InterviewSetup />, { route: '/interviews/new', path: '/interviews/new' })
  await screen.findByText('Interview settings')
}

describe('InterviewSetup: AI-availability notice before starting', () => {
  it('shows a warning with a quota-exhausted reason, and Start stays enabled', async () => {
    a.getHealth.mockResolvedValue(health({ ai_availability: { available: false, reason: 'quota_exhausted', retry_after_seconds: 120 } }))
    await open()
    expect(await screen.findByText(/AI evaluation is unavailable right now/)).toBeInTheDocument()
    expect(screen.getByText(/practise now with basic, clearly labelled scoring, or come back later/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /start interview/i })).toBeEnabled()
  })

  it('shows a warning for a rate-limited reason too', async () => {
    a.getHealth.mockResolvedValue(health({ ai_availability: { available: false, reason: 'rate_limited', retry_after_seconds: 30 } }))
    await open()
    expect(await screen.findByText(/AI evaluation is unavailable right now/)).toBeInTheDocument()
  })

  it('shows no notice when Gemini is healthy', async () => {
    a.getHealth.mockResolvedValue(health({ ai_availability: { available: true, reason: null, retry_after_seconds: null } }))
    await open()
    expect(screen.queryByText(/AI evaluation is unavailable right now/)).not.toBeInTheDocument()
  })

  it('shows no notice in permanent dev mode (no key configured)', async () => {
    a.getHealth.mockResolvedValue(health({ ai_mode: 'development', ai_availability: null }))
    await open()
    expect(screen.queryByText(/AI evaluation is unavailable right now/)).not.toBeInTheDocument()
  })
})
