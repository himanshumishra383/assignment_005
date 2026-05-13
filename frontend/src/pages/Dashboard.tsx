import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import { useAuthStore } from '../store/authStore'
import { useDocumentStore } from '../store/documentStore'

export default function Dashboard() {
  const { user } = useAuthStore()
  const { documents, fetchDocuments } = useDocumentStore()

  useEffect(() => { fetchDocuments() }, [fetchDocuments])

  const byType = { pdf: 0, audio: 0, video: 0 }
  documents.forEach((d) => { byType[d.file_type]++ })
  const recent = [...documents].sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()).slice(0, 5)

  return (
    <div className="min-h-screen bg-primary text-foreground p-8">
      <h1 className="text-2xl font-bold mb-2">Welcome, {user?.full_name ?? 'User'}</h1>
      <p className="text-foreground/50 mb-8">AI-powered document & multimedia Q&A</p>

      <div className="grid grid-cols-3 gap-4 mb-8">
        {[
          { label: 'Total Documents', value: documents.length },
          { label: 'PDFs', value: byType.pdf },
          { label: 'Audio / Video', value: byType.audio + byType.video },
        ].map(({ label, value }) => (
          <div key={label} className="bg-surface rounded-xl p-4">
            <div className="text-3xl font-bold text-accent">{value}</div>
            <div className="text-sm text-foreground/60 mt-1">{label}</div>
          </div>
        ))}
      </div>

      <div className="bg-surface rounded-xl p-6">
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-semibold">Recent Documents</h2>
          <Link to="/upload" className="text-sm text-accent hover:underline">+ Upload new</Link>
        </div>
        {recent.length === 0 ? (
          <p className="text-foreground/40 text-sm">No documents yet. Upload one to get started.</p>
        ) : (
          <div className="space-y-2">
            {recent.map((doc) => (
              <Link
                key={doc.id}
                to={`/document/${doc.id}`}
                className="flex items-center justify-between p-3 bg-primary/40 rounded-lg hover:bg-primary/60 transition-colors"
              >
                <div>
                  <p className="text-sm font-medium">{doc.filename}</p>
                  <p className="text-xs text-foreground/40">{new Date(doc.created_at).toLocaleDateString()}</p>
                </div>
                <span className={`text-xs px-2 py-0.5 rounded-full ${
                  doc.status === 'ready' ? 'bg-green-500/20 text-green-400' :
                  doc.status === 'error' ? 'bg-red-500/20 text-red-400' :
                  'bg-yellow-500/20 text-yellow-400'
                }`}>{doc.status}</span>
              </Link>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
