import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { num } from '../i18n/format.ts'
import { discard } from '../offline/outbox.ts'
import { syncNow } from '../offline/sync.ts'
import { useOutbox } from '../offline/useOutbox.ts'

/** "Offline — actions will sync later" + queued count; failed actions listed with Discard (MASTER_PROMPT 10.5). */
export default function OfflineBanner() {
  const { t, i18n } = useTranslation()
  const qc = useQueryClient()
  const { online, queued, failed } = useOutbox()
  const [open, setOpen] = useState(false)
  if (online && queued.length === 0 && failed.length === 0) return null

  return (
    <div role="status" aria-live="polite"
         className={`sticky top-0 z-40 px-4 py-2 text-sm ${online ? 'bg-amber-100 text-amber-950' : 'bg-slate-800 text-white'}`}>
      <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-3 gap-y-1">
        <span className="font-semibold">{online ? t('offline.pending_sync') : t('offline.offline')}</span>
        {queued.length > 0 && <span>{t('offline.queued', { n: num(queued.length, i18n.language) })}</span>}
        {online && queued.length > 0 && (
          <button type="button" className="min-h-11 rounded-md bg-white/80 px-3 font-semibold text-slate-900"
                  onClick={() => void syncNow(qc).catch(() => undefined)}>
            {t('offline.sync_now')}
          </button>
        )}
        {failed.length > 0 && (
          <button type="button" className="min-h-11 rounded-md bg-red-600 px-3 font-semibold text-white" aria-expanded={open}
                  onClick={() => setOpen((v) => !v)}>
            {t('offline.not_synced', { n: num(failed.length, i18n.language) })}
          </button>
        )}
      </div>
      {open && failed.length > 0 && (
        <ul className="mx-auto mt-2 max-w-5xl space-y-1">
          {failed.map((f) => (
            <li key={f.client_uuid} className="flex flex-wrap items-center gap-2 rounded-md bg-white px-2 py-1 text-slate-900">
              <span className="font-medium">{t(`offline.kind.${f.kind}`)}</span>
              <span className="text-red-700">{t(`error.${f.error_code}`, { defaultValue: t('error.generic') })}</span>
              <button type="button" className="ml-auto min-h-11 rounded-md border border-slate-300 px-2"
                      onClick={() => void discard(f.client_uuid)}>
                {t('offline.discard')}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
