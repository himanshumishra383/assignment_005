import { useCallback, useState } from 'react'
import { useDropzone, FileRejection } from 'react-dropzone'
import { useDocumentStore } from '../../store/documentStore'
import toast from 'react-hot-toast'

const MAX_SIZE = 100 * 1024 * 1024 // 100MB

const ACCEPT = {
  'application/pdf': ['.pdf'],
  'audio/mpeg': ['.mp3'],
  'audio/wav': ['.wav'],
  'audio/mp4': ['.m4a'],
  'audio/ogg': ['.ogg'],
  'video/mp4': ['.mp4'],
  'video/quicktime': ['.mov'],
  'video/x-msvideo': ['.avi'],
  'video/x-matroska': ['.mkv'],
}

export default function FileUploader() {
  const { uploadFile, uploadProgress, pollDocumentStatus } = useDocumentStore()
  const [uploading, setUploading] = useState(false)

  const onDrop = useCallback(
    async (accepted: File[], rejected: FileRejection[]) => {
      if (rejected.length > 0) {
        toast.error(rejected[0]?.errors[0]?.message || 'File rejected')
        return
      }
      if (accepted.length === 0) return
      setUploading(true)
      try {
        const doc = await uploadFile(accepted[0])
        toast.success('Upload complete — processing started')
        pollDocumentStatus(doc.id)
      } catch (e: unknown) {
        const msg = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? 'Upload failed'
        toast.error(msg)
      } finally {
        setUploading(false)
      }
    },
    [uploadFile, pollDocumentStatus]
  )

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: ACCEPT,
    maxSize: MAX_SIZE,
    multiple: false,
  })

  return (
    <div className="space-y-4">
      <div
        {...getRootProps()}
        className={`border-2 border-dashed rounded-xl p-12 text-center cursor-pointer transition-colors ${
          isDragActive ? 'border-accent bg-accent/10' : 'border-surface hover:border-accent/50'
        }`}
      >
        <input {...getInputProps()} />
        <div className="text-4xl mb-3">📁</div>
        <p className="text-foreground/70 text-sm">
          {isDragActive ? 'Drop file here' : 'Drag & drop or click to upload'}
        </p>
        <p className="text-foreground/40 text-xs mt-1">PDF, MP3, WAV, M4A, OGG, MP4, MOV, AVI, MKV · Max 100MB</p>
      </div>

      {uploading && (
        <div className="space-y-1">
          <div className="text-sm text-foreground/60">Uploading... {uploadProgress}%</div>
          <div className="h-1.5 bg-surface rounded-full overflow-hidden">
            <div
              className="h-full bg-accent transition-all duration-300"
              style={{ width: `${uploadProgress}%` }}
            />
          </div>
        </div>
      )}
    </div>
  )
}
