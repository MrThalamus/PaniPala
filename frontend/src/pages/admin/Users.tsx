import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { adminSetActive, adminUsers } from '../../api/endpoints.ts'
import { errorMessage } from '../../api/errors.ts'
import type { AdminUser } from '../../api/types.ts'
import { useAuth } from '../../auth/AuthContext.tsx'
import { localPhone } from '../../auth/phone.ts'
import Badge from '../../components/ui/Badge.tsx'
import Button from '../../components/ui/Button.tsx'
import Input from '../../components/ui/Input.tsx'
import Pager from '../../components/ui/Pager.tsx'
import Select from '../../components/ui/Select.tsx'
import Spinner from '../../components/ui/Spinner.tsx'
import { date as fmtDate } from '../../i18n/format.ts'

function ActiveToggle({ u }: { u: AdminUser }) {
  const { t } = useTranslation()
  const { user: me } = useAuth()
  const qc = useQueryClient()
  const toggle = useMutation({
    mutationFn: () => adminSetActive(u.id, !u.is_active),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['admin', 'users'] }),
  })
  if (me?.id === u.id) return null
  return (
    <>
      <Button variant={u.is_active ? 'danger' : 'primary'} onClick={() => toggle.mutate()} disabled={toggle.isPending}>
        {u.is_active ? t('admin.deactivate') : t('admin.activate')}
      </Button>
      {toggle.isError && <p role="alert" className="text-sm text-red-700">{errorMessage(t, toggle.error)}</p>}
    </>
  )
}

export default function AdminUsers() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const [q, setQ] = useState('')
  const [search, setSearch] = useState('')
  const [role, setRole] = useState('')
  const [page, setPage] = useState(1)
  useEffect(() => {
    const id = window.setTimeout(() => { setSearch(q.trim()); setPage(1) }, 300)
    return () => window.clearTimeout(id)
  }, [q])
  const users = useQuery({
    queryKey: ['admin', 'users', role, search, page],
    queryFn: () => adminUsers({ role: role || undefined, q: search || undefined, page }),
    placeholderData: keepPreviousData,
  })
  const list = users.data?.results ?? []
  const statusBadge = (u: AdminUser) => (
    <Badge tone={u.is_active ? 'green' : 'red'}>{u.is_active ? t('admin.active') : t('admin.inactive')}</Badge>
  )

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-emerald-800">{t('nav.users')}</h1>
      <div className="grid gap-3 sm:grid-cols-[1fr_14rem]">
        <Input label={t('admin.search')} type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t('admin.search_hint')} />
        <Select label={t('settings.role')} value={role} onChange={(e) => { setRole(e.target.value); setPage(1) }}>
          <option value="">{t('bills.tab.all')}</option>
          <option value="farmer">{t('role.farmer')}</option>
          <option value="owner">{t('role.owner')}</option>
          <option value="admin">{t('role.admin')}</option>
        </Select>
      </div>
      {users.isPending && <Spinner />}
      {users.isError && <p className="text-red-700">{errorMessage(t, users.error)}</p>}

      {/* cards below md */}
      <ul className="space-y-3 md:hidden">
        {list.map((u) => (
          <li key={u.id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-semibold">{u.name || '—'}</p>
              {statusBadge(u)}
            </div>
            <p className="font-mono text-sm">{localPhone(u.phone)}</p>
            <p className="text-sm text-slate-600">{t(`role.${u.role}`)} · {fmtDate(u.date_joined.slice(0, 10), lang)}</p>
            <div className="mt-2"><ActiveToggle u={u} /></div>
          </li>
        ))}
      </ul>

      {/* table from md */}
      <div className="hidden overflow-x-auto rounded-xl border border-slate-200 bg-white md:block">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-slate-600">
            <tr>
              <th className="px-3 py-2">{t('auth.name_label')}</th>
              <th className="px-3 py-2">{t('settings.phone')}</th>
              <th className="px-3 py-2">{t('settings.role')}</th>
              <th className="px-3 py-2">{t('admin.joined')}</th>
              <th className="px-3 py-2">{t('admin.status')}</th>
              <th className="px-3 py-2"><span className="sr-only">{t('admin.actions')}</span></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {list.map((u) => (
              <tr key={u.id}>
                <td className="px-3 py-2 font-medium">{u.name || '—'}</td>
                <td className="px-3 py-2 font-mono">{localPhone(u.phone)}{!u.is_banglalink && <span className="ml-1 text-xs text-amber-700">({t('admin.non_banglalink')})</span>}</td>
                <td className="px-3 py-2">{t(`role.${u.role}`)}</td>
                <td className="px-3 py-2">{fmtDate(u.date_joined.slice(0, 10), lang)}</td>
                <td className="px-3 py-2">{statusBadge(u)}</td>
                <td className="px-3 py-2 text-right"><ActiveToggle u={u} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {users.data && <Pager page={page} count={users.data.count} onPage={setPage} />}
    </div>
  )
}
