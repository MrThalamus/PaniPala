import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

/** A big number with a label; links somewhere when `to` is given. Highlighted when `alert` is true. */
export default function StatCard({ label, value, to, alert }: { label: string; value: ReactNode; to?: string; alert?: boolean }) {
  const body = (
    <>
      <p className={`text-3xl font-bold ${alert ? 'text-red-700' : 'text-slate-900'}`}>{value}</p>
      <p className="mt-1 text-sm text-slate-600">{label}</p>
    </>
  )
  const cls = `block rounded-xl border bg-white p-4 shadow-sm ${alert ? 'border-red-200' : 'border-slate-200'}`
  return to ? <Link to={to} className={`${cls} hover:border-emerald-400`}>{body}</Link> : <div className={cls}>{body}</div>
}
