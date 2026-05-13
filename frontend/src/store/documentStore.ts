import { create } from 'zustand'
import api from '../services/api'
import type { Document } from '../types'

interface DocumentState {
  documents: Document[]
  selectedDocument: Document | null
  isLoading: boolean
  uploadProgress: number
  fetchDocuments: () => Promise<void>
  uploadFile: (file: File) => Promise<Document>
  deleteDocument: (id: string) => Promise<void>
  setSelectedDocument: (doc: Document | null) => void
  pollDocumentStatus: (id: string) => void
}

export const useDocumentStore = create<DocumentState>((set, get) => ({
  documents: [],
  selectedDocument: null,
  isLoading: false,
  uploadProgress: 0,

  fetchDocuments: async () => {
    set({ isLoading: true })
    const resp = await api.get('/api/v1/documents')
    set({ documents: resp.data, isLoading: false })
  },

  uploadFile: async (file: File) => {
    const form = new FormData()
    form.append('file', file)
    const resp = await api.post('/api/v1/upload', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (e) => {
        const pct = Math.round((e.loaded * 100) / (e.total ?? 1))
        set({ uploadProgress: pct })
      },
    })
    set({ uploadProgress: 0 })
    await get().fetchDocuments()
    return resp.data
  },

  deleteDocument: async (id: string) => {
    await api.delete(`/api/v1/documents/${id}`)
    set((s) => ({ documents: s.documents.filter((d) => d.id !== id) }))
  },

  setSelectedDocument: (doc) => set({ selectedDocument: doc }),

  pollDocumentStatus: (id: string) => {
    const interval = setInterval(async () => {
      try {
        const resp = await api.get(`/api/v1/documents/${id}/status`)
        const { status } = resp.data
        if (status === 'ready' || status === 'error') {
          clearInterval(interval)
          set((s) => ({
            documents: s.documents.map((d) => (d.id === id ? { ...d, status } : d)),
          }))
        }
      } catch {
        clearInterval(interval)
      }
    }, 3000)
  },
}))
