import { useId, type InputHTMLAttributes, type ReactNode } from 'react'

export const controlCls =
  'min-h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-base focus:border-emerald-600 focus:outline-none focus:ring-2 focus:ring-emerald-600/30 aria-[invalid=true]:border-red-500'

export interface FieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: ReactNode
  error?: string
  hint?: ReactNode
}

/** Labelled input with hint and error text. */
export default function Input({ label, error, hint, className = '', id, ...rest }: FieldProps) {
  const autoId = useId()
  const inputId = id ?? autoId
  const describedBy = error ? `${inputId}-error` : hint ? `${inputId}-hint` : undefined
  return (
    <div className={className}>
      <label htmlFor={inputId} className="mb-1 block text-sm font-medium text-slate-700">{label}</label>
      <input id={inputId} className={controlCls} aria-invalid={!!error} aria-describedby={describedBy} {...rest} />
      {error ? (
        <p id={`${inputId}-error`} className="mt-1 text-sm text-red-700">{error}</p>
      ) : hint ? (
        <p id={`${inputId}-hint`} className="mt-1 text-sm text-slate-500">{hint}</p>
      ) : null}
    </div>
  )
}
