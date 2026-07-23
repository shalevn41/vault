import { useState } from 'react'
import { apiJson, ApiError } from '../lib/api'

export interface ChatMessage {
  id: number
  role: 'user' | 'assistant'
  content: string
  sources?: string[]
  confidence?: number
}

export function ChatMessageCard({ message }: { message: ChatMessage }) {
  if (message.role === 'user') {
    return (
      <div className="animate-fade-in flex flex-col self-start">
        <div className="max-w-xl rounded-2xl bg-surface px-4 py-2.5 text-sm text-text">{message.content}</div>
      </div>
    )
  }

  return <AssistantCard message={message} />
}

function AssistantCard({ message }: { message: ChatMessage }) {
  const [rating, setRating] = useState<'up' | 'down' | null>(null)
  const [sending, setSending] = useState(false)

  const confidencePct = Math.max(0, Math.min(1, message.confidence ?? 0)) * 100

  async function sendFeedback(value: 'up' | 'down') {
    if (sending) return
    setSending(true)
    try {
      await apiJson(`/messages/${message.id}/feedback`, {
        method: 'POST',
        body: JSON.stringify({ rating: value }),
      })
      setRating(value)
    } catch (err) {
      if (!(err instanceof ApiError)) throw err
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="animate-fade-in relative max-w-xl self-end overflow-hidden rounded-2xl border border-border bg-surface">
      <div className="h-[3px] w-full bg-border">
        <div className="h-full bg-accent transition-all duration-300" style={{ width: `${confidencePct}%` }} />
      </div>

      <div className="px-4 py-3">
        <p className="whitespace-pre-wrap text-sm leading-relaxed text-text">{message.content}</p>

        {message.sources && message.sources.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {message.sources.map((title) => (
              <span key={title} className="rounded-full border border-border px-2.5 py-0.5 text-xs text-muted">
                {title}
              </span>
            ))}
          </div>
        )}

        <div className="mt-3 flex items-center gap-2">
          <button
            onClick={() => sendFeedback('up')}
            className={`rounded-lg px-2 py-1 text-sm transition-colors duration-150 hover:bg-border ${
              rating === 'up' ? 'text-accent' : 'text-muted'
            }`}
            aria-label="תשובה טובה"
          >
            👍
          </button>
          <button
            onClick={() => sendFeedback('down')}
            className={`rounded-lg px-2 py-1 text-sm transition-colors duration-150 hover:bg-border ${
              rating === 'down' ? 'text-error' : 'text-muted'
            }`}
            aria-label="תשובה לא טובה"
          >
            👎
          </button>
        </div>
      </div>
    </div>
  )
}
