import { create } from 'zustand'
import { streamChat } from '../services/api'
import type { ChatMessage, ChatSession } from '../types'

interface ChatState {
  sessions: ChatSession[]
  currentSessionId: string | null
  messages: ChatMessage[]
  isStreaming: boolean
  streamingContent: string
  sendMessage: (docId: string, message: string) => Promise<void>
  loadSession: (sessionId: string) => void
  clearMessages: () => void
}

export const useChatStore = create<ChatState>((set, get) => ({
  sessions: [],
  currentSessionId: null,
  messages: [],
  isStreaming: false,
  streamingContent: '',

  sendMessage: async (docId, message) => {
    const userMsg: ChatMessage = {
      role: 'user',
      content: message,
      timestamp: new Date().toISOString(),
    }
    set((s) => ({
      messages: [...s.messages, userMsg],
      isStreaming: true,
      streamingContent: '',
    }))

    try {
      await streamChat(
        docId,
        message,
        get().currentSessionId,
        (token) => set((s) => ({ streamingContent: s.streamingContent + token })),
        (sources) => {
          const assistantMsg: ChatMessage = {
            role: 'assistant',
            content: get().streamingContent,
            timestamp: new Date().toISOString(),
            sources: sources as ChatMessage['sources'],
          }
          set((s) => ({
            messages: [...s.messages, assistantMsg],
            isStreaming: false,
            streamingContent: '',
          }))
        },
        () => set({ isStreaming: false, streamingContent: '' })
      )
    } catch (e) {
      set({ isStreaming: false, streamingContent: '' })
    }
  },

  loadSession: (sessionId) => set({ currentSessionId: sessionId }),
  clearMessages: () => set({ messages: [], currentSessionId: null, streamingContent: '' }),
}))
