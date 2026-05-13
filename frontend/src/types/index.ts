export interface User {
  id: string
  email: string
  full_name: string
  created_at: string
  is_active: boolean
}

export interface Document {
  id: string
  filename: string
  file_type: 'pdf' | 'audio' | 'video'
  status: 'processing' | 'ready' | 'error'
  chunk_count: number
  created_at: string
  user_id: string
}

export interface TranscriptSegment {
  start: number
  end: number
  text: string
  speaker?: string
}

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  timestamp: string
  sources?: Array<{ start: number; end: number; text: string; confidence?: number }>
}

export interface ChatSession {
  id: string
  document_id: string
  messages: ChatMessage[]
  created_at: string
}

export interface DocumentStatus {
  doc_id: string
  status: string
  progress_percent?: number
}
