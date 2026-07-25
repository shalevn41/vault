import { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Layout, PageHeader } from '../components/Layout'
import { apiJson } from '../lib/api'

interface Summary {
  questions_this_week: number
  active_users: number
  failed_percentage: number
}
interface TopQuestion {
  question: string
  count: number
}
interface FailedQuestion {
  question: string
  count: number
  avg_confidence: number
}
interface UsagePoint {
  date: string
  count: number
}

export function Analytics() {
  const [summary, setSummary] = useState<Summary | null>(null)
  const [top, setTop] = useState<TopQuestion[]>([])
  const [failed, setFailed] = useState<FailedQuestion[]>([])
  const [usage, setUsage] = useState<UsagePoint[]>([])
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    Promise.all([
      apiJson<Summary>('/analytics/summary'),
      apiJson<TopQuestion[]>('/analytics/top-questions'),
      apiJson<FailedQuestion[]>('/analytics/failed-questions'),
      apiJson<UsagePoint[]>('/analytics/usage'),
    ])
      .then(([s, t, f, u]) => {
        setSummary(s)
        setTop(t)
        setFailed(f)
        setUsage(u)
      })
      .catch(() => setError('לא הצלחנו לטעון את הנתונים'))
  }, [])

  return (
    <Layout>
      <PageHeader title="אנליטיקס" />

      <div className="flex flex-1 flex-col gap-6 overflow-y-auto px-8 py-6">
        {error && <p className="text-sm text-error">{error}</p>}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <StatCard label="שאלות השבוע" value={summary?.questions_this_week ?? '—'} />
          <StatCard label="משתמשים פעילים" value={summary?.active_users ?? '—'} />
          <StatCard
            label="אחוז שאלות ללא מענה"
            value={summary ? `${summary.failed_percentage}%` : '—'}
            highlight={!!summary && summary.failed_percentage > 25}
          />
        </div>

        <section className="rounded-2xl border border-border bg-surface p-5">
          <h2 className="mb-4 text-sm text-muted">שאלות ליום · 14 ימים אחרונים</h2>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={usage} margin={{ top: 4, right: 8, left: -20, bottom: 0 }}>
                <CartesianGrid stroke="#1A1A20" vertical={false} />
                <XAxis
                  dataKey="date"
                  tickFormatter={(d: string) => d.slice(5).replace('-', '/')}
                  tick={{ fill: '#8A8A93', fontSize: 11 }}
                  axisLine={{ stroke: '#1A1A20' }}
                  tickLine={false}
                />
                <YAxis
                  allowDecimals={false}
                  tick={{ fill: '#8A8A93', fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  cursor={{ fill: '#1A1A20' }}
                  contentStyle={{
                    background: '#0C0C10',
                    border: '1px solid #1A1A20',
                    borderRadius: 12,
                    color: '#EDEDEF',
                    fontSize: 12,
                  }}
                  labelFormatter={(d) => String(d)}
                  formatter={(v) => [Number(v), 'שאלות']}
                />
                {/* Animation off: recharts' grow-in can freeze mid-tween when the
                    chart mounts while the tab is backgrounded, leaving bars stuck
                    at a fraction of their real height. The spec asks for subtle
                    motion anyway. */}
                <Bar dataKey="count" fill="#CCFF00" radius={[4, 4, 0, 0]} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <QuestionTable
            title="שאלות נפוצות"
            empty="עדיין לא נשאלו שאלות"
            rows={top.map((q) => ({ question: q.question, right: String(q.count) }))}
            rightLabel="פעמים"
          />
          <QuestionTable
            title="שאלות שלא נמצאה להן תשובה"
            empty="אין שאלות ללא מענה — כל השאלות נענו מהנהלים"
            rows={failed.map((q) => ({
              question: q.question,
              right: `${q.count} · ${q.avg_confidence.toFixed(2)}`,
            }))}
            rightLabel="פעמים · ביטחון"
          />
        </div>
      </div>
    </Layout>
  )
}

function StatCard({ label, value, highlight }: { label: string; value: string | number; highlight?: boolean }) {
  return (
    <div className="rounded-2xl border border-border bg-surface px-5 py-4">
      <p className="text-xs text-muted">{label}</p>
      <p className={`mt-2 font-heebo text-4xl font-black tabular-nums ${highlight ? 'text-accent' : 'text-text'}`}>
        {value}
      </p>
    </div>
  )
}

function QuestionTable({
  title,
  rows,
  rightLabel,
  empty,
}: {
  title: string
  rows: { question: string; right: string }[]
  rightLabel: string
  empty: string
}) {
  return (
    <section className="rounded-2xl border border-border bg-surface p-5">
      <h2 className="mb-4 text-sm text-muted">{title}</h2>
      {rows.length === 0 ? (
        <p className="py-4 text-sm text-muted">{empty}</p>
      ) : (
        <table className="w-full text-right text-sm">
          <thead>
            <tr className="border-b border-border text-xs text-muted">
              <th className="pb-2 font-normal">שאלה</th>
              <th className="pb-2 font-normal whitespace-nowrap">{rightLabel}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i} className="border-b border-border/40 last:border-0">
                <td className="py-2 text-text">{r.question}</td>
                <td className="py-2 whitespace-nowrap text-muted tabular-nums">{r.right}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}
