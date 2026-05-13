import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { useDocumentStore } from '../store/documentStore'
import { useChatStore } from '../store/chatStore'
import ChatInterface from '../components/chat/ChatInterface'
import MediaPlayer from '../components/player/MediaPlayer'
import TranscriptPanel from '../components/player/TranscriptPanel'
import api from '../services/api'
import type { TranscriptSegment } from '../types'

export default function DocumentPage() {
  const { id } = useParams<{ id: string }>()
  const { documents, fetchDocuments } = useDocumentStore()
  const { clearMessages } = useChatStore()
  const [segments, setSegments] = useState<TranscriptSegment[]>([])
  const [summary, setSummary] = useState<string | null>(null)
  const [showSummary, setShowSummary] = useState(false)

  const doc = documents.find((d) => d.id === id)

  useEffect(() => {
    fetchDocuments()
    clearMessages()
  }, [id, fetchDocuments, clearMessages])

  useEffect(() => {
    if (doc && (doc.file_type === 'audio' || doc.file_type === 'video')) {
      api.get(`/api/v1/timestamps/${id}`).then((r) => setSegments(r.data.segments)).catch(() => {})
    }
  }, [doc, id])

  const handleSummarize = async () => {
    try {
      const resp = await api.get(`/api/v1/summarize/${id}`)
      setSummary(resp.data.summary)
      setShowSummary(true)
    } catch {}
  }

  if (!doc) {
    return <div className="min-h-screen bg-primary text-foreground flex items-center justify-center">Loading...</div>
  }

  const isMedia = doc.file_type === 'audio' || doc.file_type === 'video'

  return (
    <div className="h-screen bg-primary text-foreground flex flex-col">
      <div className="flex items-center gap-4 p-4 border-b border-surface">
        <h1 className="font-semibold truncate">{doc.filename}</h1>
        <span className={`text-xs px-2 py-0.5 rounded-full ${
          doc.status === 'ready' ? 'bg-green-500/20 text-green-400' : 'bg-yellow-500/20 text-yellow-400'
        }`}>{doc.status}</span>
        <button onClick={handleSummarize} className="ml-auto text-sm px-3 py-1 bg-surface rounded-lg hover:bg-surface/80">
          Summarize
        </button>
      </div>

      <div className="flex-1 flex overflow-hidden">
        {isMedia && (
          <div className="w-2/5 flex flex-col border-r border-surface overflow-hidden">
            <div className="p-4">
              <MediaPlayer fileUrl={`/api/v1/documents/${id}/file`} fileType={doc.file_type as 'audio' | 'video'} />
            </div>
            <div className="flex-1 overflow-hidden px-4 pb-4">
              <TranscriptPanel segments={segments} />
            </div>
          </div>
        )}
        <div className={isMedia ? 'w-3/5' : 'w-full'}>
          <ChatInterface documentId={id!} />
        </div>
      </div>

      {showSummary && summary && (
        <div className="fixed inset-0 bg-black/60 flex items-center justify-center p-4 z-50" onClick={() => setShowSummary(false)}>
          <div className="bg-surface rounded-2xl p-6 max-w-2xl w-full max-h-[80vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <h2 className="font-bold text-lg mb-4">Summary</h2>
            <p className="text-foreground/80 text-sm whitespace-pre-wrap">{summary}</p>
            <button onClick={() => setShowSummary(false)} className="mt-4 text-sm text-accent hover:underline">Close</button>
          </div>
        </div>
      )}
    </div>
  )
}
