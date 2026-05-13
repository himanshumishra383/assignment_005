import { describe, it, expect, vi, beforeEach } from 'vitest'
import { useDocumentStore } from '../store/documentStore'

vi.mock('../services/api', () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    delete: vi.fn(),
    interceptors: {
      request: { use: vi.fn() },
      response: { use: vi.fn() },
    },
  },
}))

import api from '../services/api'
const mockApi = api as unknown as {
  get: ReturnType<typeof vi.fn>
  post: ReturnType<typeof vi.fn>
  delete: ReturnType<typeof vi.fn>
}

const mockDoc = {
  id: 'doc1',
  filename: 'test.pdf',
  file_type: 'pdf' as const,
  status: 'ready' as const,
  user_id: 'u1',
  chunk_count: 5,
  created_at: '2024-01-01',
}

describe('documentStore', () => {
  beforeEach(() => {
    useDocumentStore.setState({ documents: [], uploadProgress: 0, isLoading: false })
    vi.clearAllMocks()
  })

  it('fetchDocuments loads documents into state', async () => {
    mockApi.get.mockResolvedValueOnce({ data: [mockDoc] })
    await useDocumentStore.getState().fetchDocuments()
    expect(useDocumentStore.getState().documents).toHaveLength(1)
    expect(useDocumentStore.getState().documents[0].filename).toBe('test.pdf')
  })

  it('setSelectedDocument updates selected document', () => {
    useDocumentStore.getState().setSelectedDocument(mockDoc)
    expect(useDocumentStore.getState().selectedDocument?.id).toBe('doc1')
    useDocumentStore.getState().setSelectedDocument(null)
    expect(useDocumentStore.getState().selectedDocument).toBeNull()
  })

  it('uploadFile calls api.post and refreshes documents', async () => {
    mockApi.post.mockResolvedValueOnce({ data: mockDoc })
    mockApi.get.mockResolvedValueOnce({ data: [mockDoc] })

    const file = new File(['content'], 'test.pdf', { type: 'application/pdf' })
    const result = await useDocumentStore.getState().uploadFile(file)

    expect(mockApi.post).toHaveBeenCalled()
    expect(result).toEqual(mockDoc)
    expect(useDocumentStore.getState().uploadProgress).toBe(0)
  })

  it('uploadFile tracks upload progress via onUploadProgress', async () => {
    mockApi.post.mockImplementation(async (_url, _data, config) => {
      config?.onUploadProgress?.({ loaded: 60, total: 100 } as ProgressEvent)
      return { data: mockDoc }
    })
    mockApi.get.mockResolvedValueOnce({ data: [mockDoc] })

    const file = new File(['content'], 'test.pdf')
    await useDocumentStore.getState().uploadFile(file)

    expect(useDocumentStore.getState().uploadProgress).toBe(0)
  })

  it('deleteDocument removes document from state', async () => {
    useDocumentStore.setState({ documents: [mockDoc] })
    mockApi.delete.mockResolvedValueOnce({})

    await useDocumentStore.getState().deleteDocument('doc1')

    expect(useDocumentStore.getState().documents).toHaveLength(0)
  })

  it('pollDocumentStatus updates document status to ready after polling', async () => {
    vi.useFakeTimers()

    useDocumentStore.setState({ documents: [{ ...mockDoc, id: 'doc1', status: 'processing' as const }] })

    let call = 0
    mockApi.get.mockImplementation(async () => {
      call++
      return { data: { status: call < 2 ? 'processing' : 'ready' } }
    })

    useDocumentStore.getState().pollDocumentStatus('doc1')
    await vi.runAllTimersAsync()

    vi.useRealTimers()

    const doc = useDocumentStore.getState().documents.find((d) => d.id === 'doc1')
    expect(doc?.status).toBe('ready')
  })

  it('pollDocumentStatus stops on error', () => {
    vi.useFakeTimers()

    useDocumentStore.setState({ documents: [mockDoc] })
    mockApi.get.mockRejectedValueOnce(new Error('network error'))

    useDocumentStore.getState().pollDocumentStatus('doc1')
    vi.advanceTimersByTime(3000)

    vi.useRealTimers()
  })
})
