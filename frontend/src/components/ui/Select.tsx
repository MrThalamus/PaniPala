import { useId, type ReactNode, type SelectHTMLAttributes } from 'react'
import { controlCls } from './Input.tsx'

export interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label: ReactNode
  error?: string
  children: ReactNode
}

export default function Select({ label, error, className = '', id, children, ...rest }: SelectProps) {
  const autoId = useId()
  const selectId = id ?? autoId
  return (
    <div className={className}>
      <label htmlFor={selectId} className="mb-1 block text-sm font-medium text-slate-700">{label}</label>
      <select id={selectId} className={controlCls} aria-invalid={!!error}
              aria-describedby={error ? `${selectId}-error` : undefined} {...rest}>
        {children}
      </select>
      {error && <p id={`${selectId}-error`} className="mt-1 text-sm text-red-700">{error}</p>}
    </div>
  )
}
