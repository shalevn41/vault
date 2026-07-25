import { useCallback, useEffect, useRef, useState } from 'react'
import { EmptyState, Layout, PageHeader } from '../components/Layout'
import { primaryButtonClass } from '../components/Modal'
import { apiJson, ApiError } from '../lib/api'

interface Doc {
  id: number
  title: string
  filename: string
  size_bytes: number
  status: 'processing' | 'ready' | 'failed'
  version: number
  created_at: string
}

const STATUS_LABELS: Record<Doc['status'], string> = {
  processing: 'בעיבוד',
  ready: 'מוכן',
  failed: 'נכשל',
}

function StatusBadge({ status }: { status: Doc['status'] }) {
  const styles: Record<Doc['status'], string> = {
    ready: 'border-accent/40 text-accent',
    processing: 'border-border text-muted',
    failed: 'border-error/40 text-error',
  }
  return (
    <span className={`rounded-full border px-2.5 py-0.5 text-xs ${styles[status]}`}>{STATUS_LABELS[status]}</span>
  )
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export function Documents() {
  const [docs, setDocs] = useState<Doc[] | null>(null)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [dragging, setDragging] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)
  const replaceInputRef = useRef<HTMLInputElement>(null)
  const replaceTargetRef = useRef<number | null>(null)

  const load = useCallback(async () => {
    try {
      setDocs(await apiJson<Doc[]>('/documents'))
    } catch {
      setError('לא הצלחנו לטעון את רשימת המסמכים')
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  // Poll only while something is still being processed, then stop on its own.
  useEffect(() => {
    if (!docs?.some((d) => d.status === 'processing')) return
    const timer = setInterval(load, 3000)
    return () => clearInterval(timer)
  }, [docs, load])

  async function upload(file: File, replaceId?: number) {
    setUploading(true)
    setError(null)
    try {
      const form = new FormData()
      form.append('file', file)
      const path = replaceId ? `/documents/${replaceId}/replace` : '/documents'
      await apiJson(path, { method: 'POST', body: form })
      await load()
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.status === 413 ? 'הקובץ גדול מ-20MB' : err.message || 'ההעלאה נכשלה')
      } else {
        setError('ההעלאה נכשלה')
      }
    } finally {
      setUploading(false)
    }
  }

  async function remove(doc: Doc) {
    if (!confirm(`למחוק את "${doc.title}"? הפעולה בלתי הפיכה.`)) return
    try {
      await apiJson(`/documents/${doc.id}`, { method: 'DELETE' })
      await load()
    } catch {
      setError('המחיקה נכשלה')
    }
  }

  return (
    <Layout>
      <PageHeader
        title="מסמכים"
        action={
          <button className={primaryButtonClass} disabled={uploading} onClick={() => fileInputRef.current?.click()}>
            {uploading ? 'מעלה...' : 'העלאת מסמך'}
          </button>
        }
      />

      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf,.docx"
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0]
          if (file) upload(file)
          e.target.value = ''
        }}
      />
      <input
        ref={replaceInputRef}
        type="file"
        accept=".pdf,.docx"
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0]
          const id = replaceTargetRef.current
          if (file && id) upload(file, id)
          replaceTargetRef.current = null
          e.target.value = ''
        }}
      />

      <div className="flex flex-1 flex-col overflow-y-auto px-8 py-6">
        <div
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault()
            setDragging(false)
            const file = e.dataTransfer.files?.[0]
            if (file) upload(file)
          }}
          onClick={() => fileInputRef.current?.click()}
          className={`mb-6 cursor-pointer rounded-2xl border border-dashed px-6 py-8 text-center transition-colors duration-150 ${
            dragging ? 'border-accent bg-surface' : 'border-border hover:border-muted'
          }`}
        >
          <p className="text-sm text-text">גרור לכאן קובץ PDF או DOCX</p>
          <p className="mt-1 text-xs text-muted">או לחץ לבחירת קובץ · עד 20MB</p>
        </div>

        {error && <p className="mb-4 text-sm text-error">{error}</p>}

        {docs === null ? (
          <p className="text-muted">טוען...</p>
        ) : docs.length === 0 ? (
          <EmptyState message="עדיין אין מסמכים — העלה את הנוהל הראשון" />
        ) : (
          <table className="w-full text-right text-sm">
            <thead>
              <tr className="border-b border-border text-xs text-muted">
                <th className="py-3 font-normal">כותרת</th>
                <th className="py-3 font-normal">קובץ</th>
                <th className="py-3 font-normal tabular-nums">גודל</th>
                <th className="py-3 font-normal tabular-nums">גרסה</th>
                <th className="py-3 font-normal">סטטוס</th>
                <th className="py-3 font-normal"></th>
              </tr>
            </thead>
            <tbody>
              {docs.map((doc) => (
                <tr key={doc.id} className="border-b border-border/50">
                  <td className="py-3 text-text">{doc.title}</td>
                  <td className="py-3 text-muted">{doc.filename}</td>
                  <td className="py-3 text-muted tabular-nums">{formatSize(doc.size_bytes)}</td>
                  <td className="py-3 text-muted tabular-nums">{doc.version}</td>
                  <td className="py-3">
                    <StatusBadge status={doc.status} />
                  </td>
                  <td className="py-3">
                    <div className="flex justify-end gap-3">
                      <button
                        className="text-xs text-muted transition-colors duration-150 hover:text-text"
                        onClick={() => {
                          replaceTargetRef.current = doc.id
                          replaceInputRef.current?.click()
                        }}
                      >
                        החלפה
                      </button>
                      <button
                        className="text-xs text-muted transition-colors duration-150 hover:text-error"
                        onClick={() => remove(doc)}
                      >
                        מחיקה
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </Layout>
  )
}
