import { Check, Copy } from 'lucide-react'
import { useState } from 'react'

/** Read-only value with a copy button. `secret` renders in a warning frame (shown once). */
export function CopyField({ label, value, secret }: { label: string; value: string; secret?: boolean }) {
  const [copied, setCopied] = useState(false)
  return (
    <div>
      <div className="label">{label}</div>
      <div
        className={`flex items-center gap-2 rounded-lg border px-3 py-2 ${
          secret ? 'border-warning/40 bg-warning/5' : 'border-line bg-raised'
        }`}
      >
        <code className="min-w-0 flex-1 truncate font-mono text-xs text-ink" title={value}>
          {value}
        </code>
        <button
          type="button"
          aria-label={`Copy ${label}`}
          className="shrink-0 rounded p-1 text-ink-3 hover:bg-overlay hover:text-ink"
          onClick={async () => {
            await navigator.clipboard?.writeText(value)
            setCopied(true)
            setTimeout(() => setCopied(false), 1500)
          }}
        >
          {copied ? <Check className="size-3.5 text-good-ink" /> : <Copy className="size-3.5" />}
        </button>
      </div>
    </div>
  )
}
