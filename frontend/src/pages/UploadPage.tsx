import { useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useDocumentStore } from '../store/documentStore'
import FileUploader from '../components/upload/FileUploader'
import toast from 'react-hot-toast'

export default function UploadPage() {
  const { documents, fetchDocuments, deleteDocument } = useDocumentStore()
  const navigate = useNavigate()

  useEffect(() => { fetchDocuments() }, [fetchDocuments])

  const handleDelete = async (id: string) => {
    try {
      await deleteDocument(id)
      toast.success('Document deleted')
    } catch {
      toast.error('Failed to delete')
    }
  }

  return (
    <div className="min-h-screen bg-primary text-foreground p-8">
      <h1 className="text-2xl font-bold mb-6">Upload Files</h1>
      <div className="max-w-2xl mb-10">
        <FileUploader />
      </div>

      <h2 className="font-semibold mb-4">Your Documents</h2>
      <div className="space-y-3">
        {documents.map((doc) => (
          <div key={doc.id} className="bg-surface rounded-xl p-4 flex items-center justify-between">
            <div>
              <p className="font-medium text-sm">{doc.filename}</p>
              <div className="flex gap-2 mt-1">
                <span className="text-xs px-2 py-0.5 bg-primary/40 rounded-full text-foreground/60 uppercase">
                  {doc.file_type}
                </span>
                <span className={`text-xs px-2 py-0.5 rounded-full ${
                  doc.status === 'ready' ? 'bg-green-500/20 text-green-400' :
                  doc.status === 'error' ? 'bg-red-500/20 text-red-400' :
                  'bg-yellow-500/20 text-yellow-400'
                }`}>{doc.status}</span>
              </div>
              <p className="text-xs text-foreground/40 mt-0.5">{new Date(doc.created_at).toLocaleString()}</p>
            </div>
            <div className="flex gap-2">
              <button
                onClick={() => navigate(`/document/${doc.id}`)}
                disabled={doc.status !== 'ready'}
                className="text-xs px-3 py-1.5 bg-accent text-white rounded-lg disabled:opacity-40"
              >
                Chat
              </button>
              <button
                onClick={() => handleDelete(doc.id)}
                className="text-xs px-3 py-1.5 bg-red-500/20 text-red-400 rounded-lg hover:bg-red-500/30"
              >
                Delete
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
