import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Sidebar } from '../components/Sidebar'
import { ChatMessageCard, type ChatMessage } from '../components/ChatMessageCard'
import { apiJson } from '../lib/api'

interface ChatApiResponse {
  conversation_id: number
  message_id: number
  answer: string
  sources: string[]
  confidence: number
}

export function Chat() {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [question, setQuestion] = useState('')
  const [conversationId, setConversationId] = useState<number | null>(null)
  const [sending, setSending] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    const trimmed = question.trim()
    if (!trimmed || sending) return

    const userMessage: ChatMessage = { id: Date.now(), role: 'user', content: trimmed }
    setMessages((prev) => [...prev, userMessage])
    setQuestion('')
    setSending(true)

    try {
      const data = await apiJson<ChatApiResponse>('/chat', {
        method: 'POST',
        body: JSON.stringify({ question: trimmed, conversation_id: conversationId }),
      })
      setConversationId(data.conversation_id)
      setMessages((prev) => [
        ...prev,
        {
          id: data.message_id,
          role: 'assistant',
          content: data.answer,
          sources: data.sources,
          confidence: data.confidence,
        },
      ])
    } catch {
      setMessages((prev) => [
        ...prev,
        { id: Date.now() + 1, role: 'assistant', content: 'אירעה שגיאה. נסה שוב.', sources: [], confidence: 0 },
      ])
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="flex h-screen bg-bg">
      <Sidebar />

      <main className="flex flex-1 flex-col">
        <div className="flex-1 overflow-y-auto px-6 py-6">
          {messages.length === 0 ? (
            <div className="flex h-full items-center justify-center">
              <p className="text-muted">שאל שאלה על נהלי הארגון שלך</p>
            </div>
          ) : (
            <div className="mx-auto flex max-w-3xl flex-col gap-3">
              {messages.map((m) => (
                <ChatMessageCard key={m.id} message={m} />
              ))}
              <div ref={bottomRef} />
            </div>
          )}
        </div>

        <form onSubmit={handleSubmit} className="border-t border-border px-6 py-4">
          <div className="mx-auto flex max-w-3xl gap-2">
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="הקלד שאלה..."
              disabled={sending}
              className="flex-1 rounded-xl border border-border bg-surface px-4 py-2.5 text-sm text-text outline-none transition-colors duration-150 focus:border-accent disabled:opacity-50"
            />
            <button
              type="submit"
              disabled={sending || !question.trim()}
              className="rounded-xl bg-accent px-5 py-2.5 text-sm font-bold text-bg transition-opacity duration-150 hover:opacity-90 disabled:opacity-50"
            >
              שלח
            </button>
          </div>
        </form>
      </main>
    </div>
  )
}
