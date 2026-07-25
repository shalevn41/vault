import type { ReactNode } from 'react'

export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 px-4"
      onClick={onClose}
      role="presentation"
    >
      <div
        className="animate-fade-in w-full max-w-md rounded-2xl border border-border bg-surface p-6"
        onClick={(e) => e.stopPropagation()}
      >
        <h2 className="mb-5 font-heebo text-xl font-black tracking-tight text-text">{title}</h2>
        {children}
      </div>
    </div>
  )
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <label className="mb-1.5 block text-xs text-muted">{label}</label>
      {children}
    </div>
  )
}

export const inputClass =
  'w-full rounded-xl border border-border bg-bg px-4 py-2.5 text-sm text-text outline-none transition-colors duration-150 focus:border-accent'

export const primaryButtonClass =
  'rounded-xl bg-accent px-5 py-2.5 text-sm font-bold text-bg transition-opacity duration-150 hover:opacity-90 disabled:opacity-50'

export const secondaryButtonClass =
  'rounded-xl border border-border px-5 py-2.5 text-sm text-muted transition-colors duration-150 hover:text-text'
