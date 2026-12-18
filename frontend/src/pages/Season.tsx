import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { getAgreement, listAgreements, listPumps } from '../api/endpoints.ts'
import { errorMessage } from '../api/errors.ts'
import type { Agreement } from '../api/types.ts'
import { BillStatusBadge } from '../components/BillCard.tsx'
import Badge from '../components/ui/Badge.tsx'
import Button from '../components/ui/Button.tsx'
import Card from '../components/ui/Card.tsx'
import EmptyState from '../components/ui/EmptyState.tsx'
import Select from '../components/ui/Select.tsx'
import SkeletonList from '../components/ui/Skeleton.tsx'
import { date as fmtDate, digits, duration, num, taka } from '../i18n/format.ts'
import { useAreaText } from '../lib/area.ts'

/** Installments and water log of one season plan (loaded when opened). */
function AgreementDetails({ id, billBase }: { id: number; billBase: string }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const detail = useQuery({ queryKey: ['agreements', id], queryFn: () => getAgreement(id) })
  if (detail.isPending) return <SkeletonList rows={2} />
  if (detail.isError) return <p className="text-red-700">{errorMessage(t, detail.error)}</p>
  const a = detail.data
  return (
    <div className="mt-3 grid gap-4 border-t border-slate-100 pt-3 md:grid-cols-2">
      <div>
        <h3 className="font-semibold">{t('season.installments')}</h3>
        <ul className="mt-1 divide-y divide-slate-100">
          {a.bills.map((b) => (
            <li key={b.id}>
              <Link to={`${billBase}/${b.id}`} className="flex min-h-11 items-center justify-between gap-2 py-2">
                <span>
                  {digits(`${b.installment_no}/${b.installment_count}`, lang)} · {taka(b.amount_taka, lang)}
                  {b.due_date && <span className="text-sm text-slate-500"> · {t('season.due')} {fmtDate(b.due_date, lang)}</span>}
                </span>
                <BillStatusBadge status={b.status} />
              </Link>
            </li>
          ))}
        </ul>
      </div>
      <div>
        <h3 className="font-semibold">{t('season.water_log')}</h3>
        {a.turns.length === 0 ? (
          <p className="mt-1 text-slate-500">{t('season.no_turns')}</p>
        ) : (
          <ul className="mt-1 divide-y divide-slate-100 text-sm">
            {a.turns.map((x) => (
              <li key={x.booking_id} className="flex min-h-11 flex-wrap items-center justify-between gap-x-3 py-2">
                <span>{t('season.turn_row', { date: fmtDate(x.date, lang), slot: digits(String(x.slot_no), lang) })}</span>
                <span className="font-medium">
                  {duration(x.run_seconds ?? 0, lang)}
                  {(x.paused_seconds ?? 0) > 0 && (
                    <span className="font-normal text-orange-800"> · {t('season.paused')} {duration(x.paused_seconds ?? 0, lang)}</span>
                  )}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}

function AgreementCard({ a, showFarmer, billBase }: { a: Agreement; showFarmer: boolean; billBase: string }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const areaText = useAreaText()
  const [open, setOpen] = useState(false)
  const stat = (label: string, value: string) => (
    <div className="rounded-lg bg-slate-50 p-2">
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd className="font-semibold">{value}</dd>
    </div>
  )
  return (
    <li className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="text-lg font-semibold">{showFarmer ? a.farmer.name : a.pump.name}</p>
          <p className="text-slate-600">{a.plot.name} · {areaText(a.area_decimal)}{showFarmer ? ` · ${a.pump.name}` : ''}</p>
        </div>
        <Badge tone={a.status === 'active' ? 'green' : 'slate'}>{t(`season.status.${a.status}`)}</Badge>
      </div>
      <p className="mt-2 text-slate-700">
        {t('season.formula', { area: areaText(a.area_decimal), rate: taka(a.bigha_rate, lang), total: taka(a.total_taka, lang) })}
      </p>
      <dl className="mt-3 grid grid-cols-2 gap-2 text-center text-sm sm:grid-cols-3 lg:grid-cols-6">
        {stat(t('season.total'), taka(a.total_taka, lang))}
        {stat(t('season.billed'), taka(a.billed_taka, lang))}
        {stat(t('season.paid'), taka(a.paid_taka, lang))}
        {stat(t('season.turns'), num(a.turns_count, lang))}
        {stat(t('season.water_hours'), duration(a.run_seconds_total, lang))}
        {stat(t('season.hours_per_bigha'), num(a.hours_per_bigha, lang))}
      </dl>
      <Button variant="ghost" className="mt-2" aria-expanded={open} onClick={() => setOpen((v) => !v)}>
        {open ? t('season.hide') : t('season.details')}
      </Button>
      {open && <AgreementDetails id={a.id} billBase={billBase} />}
    </li>
  )
}

/** Season plans of per-bigha pumps: owner (all farmers, filter by pump) or farmer (own plots). */
export default function Season({ role }: { role: 'owner' | 'farmer' }) {
  const { t } = useTranslation()
  const [pump, setPump] = useState<number | 0>(0)
  const pumps = useQuery({ queryKey: ['pumps'], queryFn: () => listPumps(), enabled: role === 'owner' })
  const agreements = useQuery({
    queryKey: ['agreements', 'list', role, pump],
    queryFn: () => listAgreements(pump ? { pump } : {}),
  })
  const bighaPumps = (pumps.data?.results ?? []).filter((p) => p.billing_mode === 'per_bigha')
  const list = agreements.data?.results ?? []
  const billBase = role === 'owner' ? '/o/bills' : '/f/bills'
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-emerald-800">{t('season.title')}</h1>
      <p className="text-slate-600">{t('season.intro')}</p>
      {role === 'owner' && bighaPumps.length > 1 && (
        <Card>
          <Select label={t('booking.pump')} value={pump} onChange={(e) => setPump(Number(e.target.value))} className="sm:max-w-xs">
            <option value={0}>{t('season.all_pumps')}</option>
            {bighaPumps.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </Select>
        </Card>
      )}
      {agreements.isPending && <SkeletonList />}
      {agreements.isError && <p className="text-red-700">{errorMessage(t, agreements.error)}</p>}
      {agreements.data && list.length === 0 && <EmptyState title={t('season.empty')} />}
      {list.length > 0 && (
        <>
          <ul className="space-y-3">
            {list.map((a) => <AgreementCard key={a.id} a={a} showFarmer={role === 'owner'} billBase={billBase} />)}
          </ul>
          <p className="text-sm text-slate-500">{t('season.compare_hint')}</p>
        </>
      )}
    </div>
  )
}
