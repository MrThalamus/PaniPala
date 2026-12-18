import type { ReactNode } from 'react'

/** Two-to-four option toggle (radio-group semantics), large touch targets. */
export default function Segmented<T extends string | number>({ label, value, options, onChange, disabled }: {
  label: ReactNode
  value: T
  options: { value: T; label: ReactNode }[]
  onChange: (v: T) => void
  disabled?: boolean
}) {
  return (
    <fieldset disabled={disabled} className={disabled ? 'opacity-60' : undefined}>
      <legend className="mb-1 block text-sm font-medium text-slate-700">{label}</legend>
      <div className="grid gap-2" style={{ gridTemplateColumns: `repeat(${options.length}, minmax(0, 1fr))` }}>
        {options.map((o) => (
          <button key={String(o.value)} type="button" aria-pressed={value === o.value} onClick={() => onChange(o.value)}
                  className={`min-h-11 rounded-lg border-2 px-2 font-semibold ${
                    value === o.value ? 'border-emerald-600 bg-emerald-50 text-emerald-800' : 'border-slate-200 text-slate-700'}`}>
            {o.label}
          </button>
        ))}
      </div>
    </fieldset>
  )
}
