import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'

export const TOAST_EVENT = 'panipala:toast'

export interface ToastDetail {
  message: string
  tone?: 'error' | 'success'
}

/** Show a short message from anywhere (e.g. the QueryClient's error handler). */
export function toast(message: string, tone: ToastDetail['tone'] = 'error') {
  window.dispatchEvent(new CustomEvent<ToastDetail>(TOAST_EVENT, { detail: { message, tone } }))
}

interface Item extends ToastDetail {
  id: number
}

let nextId = 1
const SHOW_MS = 5000

/** Toast stack, bottom of the screen above the bottom nav. */
export default function Toaster() {
  const { t } = useTranslation()
  const [items, setItems] = useState<Item[]>([])
  useEffect(() => {
    const onToast = (e: Event) => {
      const detail = (e as CustomEvent<ToastDetail>).detail
      const id = nextId++
      setItems((list) => (list.some((x) => x.message === detail.message) ? list : [...list.slice(-2), { ...detail, id }]))
      window.setTimeout(() => setItems((list) => list.filter((x) => x.id !== id)), SHOW_MS)
    }
    window.addEventListener(TOAST_EVENT, onToast)
    return () => window.removeEventListener(TOAST_EVENT, onToast)
  }, [])
  if (items.length === 0) return null
  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-20 z-50 flex flex-col items-center gap-2 px-4 md:bottom-6"
         role="status" aria-live="polite">
      {items.map((it) => (
        <div key={it.id}
             className={`pointer-events-auto flex w-full max-w-md items-start gap-3 rounded-xl px-4 py-3 text-white shadow-lg ${
               it.tone === 'success' ? 'bg-emerald-700' : 'bg-slate-900'}`}>
          <p className="flex-1">{it.message}</p>
          <button type="button" className="min-h-11 min-w-11 -my-2 -mr-2 rounded-lg text-xl" aria-label={t('common.close')}
                  onClick={() => setItems((list) => list.filter((x) => x.id !== it.id))}>×</button>
        </div>
      ))}
    </div>
  )
}
