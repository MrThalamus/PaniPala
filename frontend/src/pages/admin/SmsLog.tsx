import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { adminSms } from '../../api/endpoints.ts'
import { errorMessage } from '../../api/errors.ts'
import Badge from '../../components/ui/Badge.tsx'
import EmptyState from '../../components/ui/EmptyState.tsx'
import Input from '../../components/ui/Input.tsx'
import Pager from '../../components/ui/Pager.tsx'
import SkeletonList from '../../components/ui/Skeleton.tsx'
import { dateTime, phone as fmtPhone } from '../../i18n/format.ts'

export default function AdminSmsLog() {
  const { t, i18n } = useTranslation()
  const [phone, setPhone] = useState('')
  const [filter, setFilter] = useState('')
  const [page, setPage] = useState(1)
  useEffect(() => {
    const id = window.setTimeout(() => { setFilter(phone.trim()); setPage(1) }, 300)
    return () => window.clearTimeout(id)
  }, [phone])
  const sms = useQuery({
    queryKey: ['admin', 'sms', filter, page],
    queryFn: () => adminSms({ phone: filter || undefined, page }),
    placeholderData: keepPreviousData,
  })
  const list = sms.data?.results ?? []
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-emerald-800">{t('admin.sms_log')}</h1>
      <Input label={t('dev.filter_phone')} type="search" inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)}
             className="sm:max-w-sm" />
      {sms.isPending && <SkeletonList />}
      {sms.isError && <p className="text-red-700">{errorMessage(t, sms.error)}</p>}
      {sms.data && list.length === 0 && <EmptyState title={t('dev.empty')} />}
      <ul className="space-y-2">
        {list.map((m) => (
          <li key={m.id} className="rounded-xl border border-slate-200 bg-white p-3 shadow-sm">
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <Badge tone={m.direction === 'in' ? 'blue' : 'green'}>{m.direction === 'in' ? t('dev.direction_in') : t('dev.direction_out')}</Badge>
              <span className="font-mono font-semibold">{fmtPhone(m.phone, i18n.language)}</span>
              {m.user_name && <span className="text-slate-600">{m.user_name}</span>}
              <span className="ml-auto text-xs text-slate-500">{dateTime(m.created_at, i18n.language, true)}</span>
            </div>
            <p className="mt-1 break-words whitespace-pre-wrap">{m.body}</p>
            <div className="mt-1 flex flex-wrap gap-1.5">
              <Badge tone={m.status === 'failed' ? 'red' : 'slate'}>{t(`sms.status.${m.status}`)}</Badge>
              {m.delivery_status && <Badge tone="slate">{m.delivery_status}</Badge>}
              {m.kind && <Badge tone="slate">{m.kind}</Badge>}
              {m.retries > 0 && <Badge tone="amber">{t('admin.retries', { n: m.retries })}</Badge>}
            </div>
            {m.error && <p className="mt-1 text-sm text-red-700">{m.error}</p>}
          </li>
        ))}
      </ul>
      {sms.data && <Pager page={page} count={sms.data.count} onPage={setPage} />}
    </div>
  )
}
