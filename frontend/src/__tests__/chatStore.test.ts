import { describe, it, expect, vi, beforeEach } from 'vitest'
import { useChatStore } from '../store/chatStore'

vi.mock('../services/api', () => ({
  streamChat: vi.fn(),
  default: {
    interceptors: {
      request: { use: vi.fn() },
      response: { use: vi.fn() },
    },
  },
}))

import { streamChat } from '../services/api'
const mockStreamChat = streamChat as ReturnType<typeof vi.fn>

describe('chatStore', () => {
  beforeEach(() => {
    useChatStore.setState({
      messages: [],
      isStreaming: false,
      streamingContent: '',
      currentSessionId: null,
    })
    vi.clearAllMocks()
  })

  it('loadSession sets currentSessionId', () => {
    useChatStore.getState().loadSession('session-1')
    expect(useChatStore.getState().currentSessionId).toBe('session-1')
  })

  it('clearMessages resets state', () => {
    useChatStore.setState({
      messages: [{ role: 'user', content: 'hi', timestamp: '' }],
      currentSessionId: 'sess',
    })
    useChatStore.getState().clearMessages()
    expect(useChatStore.getState().messages).toHaveLength(0)
    expect(useChatStore.getState().currentSessionId).toBeNull()
  })

  it('sendMessage adds user message and calls streamChat', async () => {
    mockStreamChat.mockImplementation(async (_docId, _msg, _sessionId, onToken, onDone) => {
      onToken('Hello')
      onToken(' World')
      onDone([])
    })

    await useChatStore.getState().sendMessage('doc1', 'test message')

    const messages = useChatStore.getState().messages
    expect(messages[0].role).toBe('user')
    expect(messages[0].content).toBe('test message')
    expect(messages[1].role).toBe('assistant')
    expect(messages[1].content).toContain('Hello')
    expect(useChatStore.getState().isStreaming).toBe(false)
  })

  it('sendMessage handles error from streamChat', async () => {
    mockStreamChat.mockRejectedValueOnce(new Error('stream error'))

    await useChatStore.getState().sendMessage('doc1', 'failing message')

    expect(useChatStore.getState().isStreaming).toBe(false)
    expect(useChatStore.getState().streamingContent).toBe('')
  })

  it('sendMessage accumulates streaming content via onToken', async () => {
    mockStreamChat.mockImplementation(async (_d, _m, _s, onToken, onDone) => {
      onToken('chunk1')
      onToken('chunk2')
      onDone([{ start: 1.0, end: 2.0, text: 'test' }])
    })

    await useChatStore.getState().sendMessage('doc1', 'stream test')

    const assistant = useChatStore.getState().messages.find((m) => m.role === 'assistant')
    expect(assistant?.content).toBe('chunk1chunk2')
    expect(assistant?.sources).toHaveLength(1)
  })
})
