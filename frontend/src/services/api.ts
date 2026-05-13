import axios from 'axios'
import { BASE_URL } from '../config/api'
import { createParser } from 'eventsource-parser'

const api = axios.create({
  baseURL: BASE_URL,
  timeout: 30000,
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('token')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

export default api

export async function streamChat(
  docId: string,
  message: string,
  sessionId: string | null,
  onToken: (token: string) => void,
  onDone: (sources: unknown[]) => void,
  onError?: (err: string) => void
): Promise<void> {
  const token = localStorage.getItem('token')
  const response = await fetch(`${BASE_URL}/api/v1/chat/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ document_id: docId, message, session_id: sessionId }),
  })

  if (!response.ok) {
    onError?.(`HTTP ${response.status}`)
    return
  }

  const parser = createParser((event) => {
    if (event.type !== 'event') return
    if (event.data === '[DONE]') return
    try {
      const parsed = JSON.parse(event.data)
      if (parsed.type === 'token') onToken(parsed.content)
      if (parsed.type === 'done') onDone(parsed.sources ?? [])
      if (parsed.type === 'error') onError?.(parsed.content)
    } catch {}
  })

  const reader = response.body!.getReader()
  const decoder = new TextDecoder()
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    parser.feed(decoder.decode(value))
  }
}
