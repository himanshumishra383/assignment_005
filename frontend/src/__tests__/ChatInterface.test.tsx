import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'

vi.mock('../store/chatStore', () => ({
  useChatStore: vi.fn(),
}))

vi.mock('../store/playerStore', () => ({
  usePlayerStore: () => ({ setTargetTimestamp: vi.fn() }),
}))

import { useChatStore } from '../store/chatStore'
import ChatInterface from '../components/chat/ChatInterface'

const mockUseChatStore = useChatStore as unknown as ReturnType<typeof vi.fn>

const defaultState = {
  messages: [
    { role: 'user', content: 'Hello', timestamp: '', sources: [] },
    { role: 'assistant', content: 'Hi there!', timestamp: '', sources: [{ start: 1.0, end: 3.0, text: 'hi' }] },
  ],
  isStreaming: false,
  streamingContent: '',
  sendMessage: vi.fn().mockResolvedValue(undefined),
}

describe('ChatInterface', () => {
  beforeEach(() => {
    mockUseChatStore.mockReturnValue({ ...defaultState, sendMessage: vi.fn().mockResolvedValue(undefined) })
  })

  it('renders user and assistant messages', () => {
    render(<ChatInterface documentId="doc1" />)
    expect(screen.getByText('Hello')).toBeInTheDocument()
    expect(screen.getByText('Hi there!')).toBeInTheDocument()
  })

  it('renders timestamp chip for assistant message with sources', () => {
    render(<ChatInterface documentId="doc1" />)
    expect(screen.getByText('▶')).toBeInTheDocument()
  })

  it('renders input textarea and send button', () => {
    render(<ChatInterface documentId="doc1" />)
    expect(screen.getByPlaceholderText(/ask a question/i)).toBeInTheDocument()
    expect(screen.getByText('Send')).toBeInTheDocument()
  })

  it('send button is disabled when input is empty', () => {
    render(<ChatInterface documentId="doc1" />)
    const btn = screen.getByText('Send') as HTMLButtonElement
    expect(btn.disabled).toBe(true)
  })

  it('clicking Send button calls sendMessage with typed text', () => {
    const mockSend = vi.fn().mockResolvedValue(undefined)
    mockUseChatStore.mockReturnValue({ ...defaultState, sendMessage: mockSend })

    render(<ChatInterface documentId="doc1" />)
    const textarea = screen.getByPlaceholderText(/ask a question/i)
    fireEvent.change(textarea, { target: { value: 'my question' } })
    fireEvent.click(screen.getByText('Send'))
    expect(mockSend).toHaveBeenCalledWith('doc1', 'my question')
  })

  it('pressing Enter without Shift triggers sendMessage', () => {
    const mockSend = vi.fn().mockResolvedValue(undefined)
    mockUseChatStore.mockReturnValue({ ...defaultState, sendMessage: mockSend })

    render(<ChatInterface documentId="doc1" />)
    const textarea = screen.getByPlaceholderText(/ask a question/i)
    fireEvent.change(textarea, { target: { value: 'enter test' } })
    fireEvent.keyDown(textarea, { key: 'Enter', shiftKey: false })
    expect(mockSend).toHaveBeenCalledWith('doc1', 'enter test')
  })

  it('pressing Shift+Enter does not trigger sendMessage', () => {
    const mockSend = vi.fn().mockResolvedValue(undefined)
    mockUseChatStore.mockReturnValue({ ...defaultState, sendMessage: mockSend })

    render(<ChatInterface documentId="doc1" />)
    const textarea = screen.getByPlaceholderText(/ask a question/i)
    fireEvent.change(textarea, { target: { value: 'newline' } })
    fireEvent.keyDown(textarea, { key: 'Enter', shiftKey: true })
    expect(mockSend).not.toHaveBeenCalled()
  })

  it('shows animated dots when streaming with no content yet', () => {
    mockUseChatStore.mockReturnValue({
      ...defaultState,
      isStreaming: true,
      streamingContent: '',
    })
    const { container } = render(<ChatInterface documentId="doc1" />)
    expect(container.querySelector('.animate-bounce')).toBeInTheDocument()
  })

  it('shows streaming content when available', () => {
    mockUseChatStore.mockReturnValue({
      ...defaultState,
      isStreaming: true,
      streamingContent: 'Generating answer...',
    })
    render(<ChatInterface documentId="doc1" />)
    expect(screen.getByText('Generating answer...')).toBeInTheDocument()
  })

  it('send button is disabled while streaming', () => {
    mockUseChatStore.mockReturnValue({
      ...defaultState,
      isStreaming: true,
      streamingContent: '',
    })
    render(<ChatInterface documentId="doc1" />)
    const btn = screen.getByText('Send') as HTMLButtonElement
    expect(btn.disabled).toBe(true)
  })
})
