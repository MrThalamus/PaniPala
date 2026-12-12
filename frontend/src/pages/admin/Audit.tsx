import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { adminAudit } from '../../api/endpoints.ts'
import { errorMessage } from '../../api/errors.ts'
import Badge from '../../components/ui/Badge.tsx'
import EmptyState from '../../components/ui/EmptyState.tsx'
import Pager from '../../components/ui/Pager.tsx'
import SkeletonList from '../../components/ui/Skeleton.tsx'
import { dateTime } from '../../i18n/format.ts'

export default function AdminAudit() {
  const { t, i18n } = useTranslation()
  const [page, setPage] = useState(1)
  const audit = useQuery({ queryKey: ['admin', 'audit', page], queryFn: () => adminAudit(page), placeholderData: keepPreviousData })
  const list = audit.data?.results ?? []
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-emerald-800">{t('admin.audit_log')}</h1>
      {audit.isPending && <SkeletonList />}
      {audit.isError && <p className="text-red-700">{errorMessage(t, audit.error)}</p>}
      {audit.data && list.length === 0 && <EmptyState title={t('admin.no_audit')} />}
      <ul className="space-y-2">
        {list.map((a) => (
          <li key={a.id} className="rounded-xl border border-slate-200 bg-white p-3 text-sm shadow-sm">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono font-semibold">{a.action}</span>
              <span className="text-slate-600">{a.object_type}#{a.object_id}</span>
              <Badge tone="slate">{t(`source.${a.source}`, { defaultValue: a.source })}</Badge>
              <span className="ml-auto text-xs text-slate-500">{dateTime(a.created_at, i18n.language)}</span>
            </div>
            <p className="mt-1 text-slate-700">{a.actor_name || t('source.system')}</p>
            <details className="mt-1">
              <summary className="min-h-11 cursor-pointer py-2 text-emerald-700">{t('admin.changes')}</summary>
              <div className="grid gap-2 md:grid-cols-2">
                <pre className="overflow-x-auto rounded-lg bg-slate-50 p-2 text-xs">{JSON.stringify(a.before, null, 2)}</pre>
                <pre className="overflow-x-auto rounded-lg bg-slate-50 p-2 text-xs">{JSON.stringify(a.after, null, 2)}</pre>
              </div>
            </details>
          </li>
        ))}
      </ul>
      {audit.data && <Pager page={page} count={audit.data.count} onPage={setPage} />}
    </div>
  )
}
