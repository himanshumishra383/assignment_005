import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { usePlayerStore } from '../store/playerStore'

vi.mock('../store/playerStore', () => ({
  usePlayerStore: vi.fn(),
}))

import TranscriptPanel from '../components/player/TranscriptPanel'

const mockUsePlayerStore = usePlayerStore as unknown as ReturnType<typeof vi.fn>

const segments = [
  { start: 0.0, end: 5.0, text: 'Hello world' },
  { start: 5.0, end: 10.0, text: 'Goodbye world' },
  { start: 10.0, end: 15.0, text: 'Testing transcripts' },
]

describe('TranscriptPanel', () => {
  beforeEach(() => {
    mockUsePlayerStore.mockImplementation((selector: (s: { currentTime: number; setTargetTimestamp: () => void }) => unknown) =>
      selector({ currentTime: 0, setTargetTimestamp: vi.fn() })
    )
  })

  it('renders all segments', () => {
    render(<TranscriptPanel segments={segments} />)
    expect(screen.getByText('Hello world')).toBeInTheDocument()
    expect(screen.getByText('Goodbye world')).toBeInTheDocument()
    expect(screen.getByText('Testing transcripts')).toBeInTheDocument()
  })

  it('renders search input', () => {
    render(<TranscriptPanel segments={segments} />)
    expect(screen.getByPlaceholderText('Search transcript...')).toBeInTheDocument()
  })

  it('filters segments by search query', () => {
    render(<TranscriptPanel segments={segments} />)
    const input = screen.getByPlaceholderText('Search transcript...')
    fireEvent.change(input, { target: { value: 'hello' } })
    expect(screen.getByText('Hello world')).toBeInTheDocument()
    expect(screen.queryByText('Goodbye world')).not.toBeInTheDocument()
  })

  it('clicking segment calls setTargetTimestamp', () => {
    const mockSet = vi.fn()
    mockUsePlayerStore.mockImplementation((selector: (s: { currentTime: number; setTargetTimestamp: typeof mockSet }) => unknown) =>
      selector({ currentTime: 0, setTargetTimestamp: mockSet })
    )
    render(<TranscriptPanel segments={segments} />)
    fireEvent.click(screen.getByText('Hello world'))
    expect(mockSet).toHaveBeenCalledWith(0.0)
  })

  it('highlights active segment based on currentTime', () => {
    mockUsePlayerStore.mockImplementation((selector: (s: { currentTime: number; setTargetTimestamp: () => void }) => unknown) =>
      selector({ currentTime: 6, setTargetTimestamp: vi.fn() })
    )
    const { container } = render(<TranscriptPanel segments={segments} />)
    const activeSegments = container.querySelectorAll('.bg-accent\\/30')
    expect(activeSegments.length).toBeGreaterThan(0)
  })

  it('renders empty when no segments match search', () => {
    render(<TranscriptPanel segments={segments} />)
    const input = screen.getByPlaceholderText('Search transcript...')
    fireEvent.change(input, { target: { value: 'xyz-no-match' } })
    expect(screen.queryByText('Hello world')).not.toBeInTheDocument()
  })

  it('renders timestamp labels', () => {
    render(<TranscriptPanel segments={segments} />)
    expect(screen.getByText('[0:00]')).toBeInTheDocument()
    expect(screen.getByText('[0:05]')).toBeInTheDocument()
  })
})
