import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { createPlot, deletePlot, listPlots, listPumps, updatePlot } from '../../api/endpoints.ts'
import { errorMessage, fieldErrors } from '../../api/errors.ts'
import type { Plot, PlotInput } from '../../api/types.ts'
import Badge from '../../components/ui/Badge.tsx'
import Button from '../../components/ui/Button.tsx'
import Card from '../../components/ui/Card.tsx'
import EmptyState from '../../components/ui/EmptyState.tsx'
import Input from '../../components/ui/Input.tsx'
import Segmented from '../../components/ui/Segmented.tsx'
import SkeletonList from '../../components/ui/Skeleton.tsx'
import { digits, num } from '../../i18n/format.ts'
import { useRateLabel } from '../../lib/area.ts'

const BIGHA = 33 // 1 bigha = 33 decimal

type Unit = 'bigha' | 'decimal'

export function toDecimal(value: string, unit: Unit): number {
  const n = Number(value)
  if (!Number.isFinite(n) || n <= 0) return 0
  return unit === 'bigha' ? Math.round(n * BIGHA) : Math.round(n)
}

function useArea() {
  const { t, i18n } = useTranslation()
  return (decimal: number) => {
    const bigha = Math.round((decimal / BIGHA) * 100) / 100
    return t('plot.area_both', { bigha: num(bigha, i18n.language), decimal: num(decimal, i18n.language) })
  }
}

function useDebounced<T>(value: T, ms = 300): T {
  const [v, setV] = useState(value)
  useEffect(() => {
    const id = window.setTimeout(() => setV(value), ms)
    return () => window.clearTimeout(id)
  }, [value, ms])
  return v
}

interface PumpChoice {
  id: number
  name: string
}

function PumpPicker({ value, onChange, error }: { value: PumpChoice | null; onChange: (p: PumpChoice | null) => void; error?: string }) {
  const { t } = useTranslation()
  const [q, setQ] = useState('')
  const query = useDebounced(q.trim())
  const pumps = useQuery({ queryKey: ['pumps', 'search', query], queryFn: () => listPumps(query || undefined) })
  const rateLabel = useRateLabel()

  if (value) {
    return (
      <div>
        <p className="mb-1 text-sm font-medium text-slate-700">{t('plot.nearest_pump')}</p>
        <div className="flex min-h-11 items-center justify-between gap-2 rounded-lg border border-emerald-300 bg-emerald-50 px-3">
          <span className="truncate font-medium">{value.name}</span>
          <Button variant="ghost" onClick={() => onChange(null)}>{t('plot.change_pump')}</Button>
        </div>
      </div>
    )
  }
  return (
    <div>
      <Input label={t('plot.nearest_pump')} value={q} onChange={(e) => setQ(e.target.value)} type="search"
             placeholder={t('plot.search_pump')} error={error} hint={t('common.optional')} />
      <ul className="mt-2 max-h-56 divide-y divide-slate-100 overflow-y-auto rounded-lg border border-slate-200" aria-live="polite">
        {pumps.isPending && <li className="px-3 py-2 text-slate-500">{t('common.loading')}</li>}
        {pumps.data?.results.length === 0 && <li className="px-3 py-2 text-slate-500">{t('plot.no_pumps_found')}</li>}
        {pumps.data?.results.map((p) => (
          <li key={p.id}>
            <button type="button" onClick={() => onChange({ id: p.id, name: p.name })}
                    className="flex min-h-12 w-full flex-col items-start justify-center px-3 py-1.5 text-left hover:bg-slate-50">
              <span className="font-medium">{p.name}</span>
              <span className="text-sm text-slate-500">{p.village}, {p.upazila} · {p.owner.name} · {rateLabel(p)}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}

function PlotForm({ plot, onDone }: { plot: Plot | null; onDone: () => void }) {
  const { t, i18n } = useTranslation()
  const qc = useQueryClient()
  const [name, setName] = useState(plot?.name ?? '')
  const [unit, setUnit] = useState<Unit>('bigha')
  const [area, setArea] = useState(() =>
    plot ? String(Math.round((plot.area_decimal / BIGHA) * 100) / 100) : '')
  const [pump, setPump] = useState<PumpChoice | null>(plot?.pump_id ? { id: plot.pump_id, name: plot.pump_name ?? '' } : null)
  const [isDefault, setIsDefault] = useState(plot?.is_default ?? false)
  const decimal = toDecimal(area, unit)

  const changeUnit = (next: Unit) => {
    if (next === unit) return
    const n = Number(area)
    if (Number.isFinite(n) && n > 0) {
      setArea(next === 'decimal' ? String(Math.round(n * BIGHA)) : String(Math.round((n / BIGHA) * 100) / 100))
    }
    setUnit(next)
  }

  const save = useMutation({
    mutationFn: () => {
      const body: PlotInput = { name: name.trim(), area_decimal: decimal, pump_id: pump?.id ?? null, is_default: isDefault }
      return plot ? updatePlot(plot.id, body) : createPlot(body)
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['plots'] })
      onDone()
    },
  })
  const errors = fieldErrors(t, save.error)

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    save.mutate()
  }

  return (
    <Card title={plot ? t('plot.edit_title') : t('plot.add_title')}>
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        <Input label={t('plot.name')} value={name} maxLength={60} onChange={(e) => setName(e.target.value)}
               error={errors.name} placeholder={t('plot.name_placeholder')} />
        <div className="grid gap-3 sm:grid-cols-2">
          <Segmented label={t('plot.unit')} value={unit} onChange={changeUnit}
                     options={[{ value: 'bigha', label: t('plot.bigha') }, { value: 'decimal', label: t('plot.decimal') }]} />
          <Input label={t('plot.area')} type="number" inputMode="decimal" min={0} step={unit === 'bigha' ? 0.01 : 1}
                 value={area} onChange={(e) => setArea(e.target.value)} error={errors.area_decimal}
                 hint={decimal > 0 ? t('plot.equals_decimal', { decimal: num(decimal, i18n.language) }) : t('plot.bigha_hint')} />
        </div>
        <PumpPicker value={pump} onChange={setPump} error={errors.pump_id} />
        <label className="flex min-h-11 items-center gap-3">
          <input type="checkbox" className="h-5 w-5 accent-emerald-700" checked={isDefault}
                 disabled={plot?.is_default} onChange={(e) => setIsDefault(e.target.checked)} />
          <span>{t('plot.make_default')}</span>
        </label>
        {save.isError && (
          <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-red-800">
            {Object.keys(errors).length ? t('error.validation_error') : errorMessage(t, save.error)}
          </p>
        )}
        <div className="flex flex-col gap-2 sm:flex-row">
          <Button type="submit" disabled={save.isPending}>{save.isPending ? t('common.loading') : t('common.save')}</Button>
          <Button variant="secondary" onClick={onDone}>{t('common.cancel')}</Button>
        </div>
      </form>
    </Card>
  )
}

function PlotRow({ plot, onEdit }: { plot: Plot; onEdit: () => void }) {
  const { t, i18n } = useTranslation()
  const qc = useQueryClient()
  const area = useArea()
  const [confirming, setConfirming] = useState(false)
  const remove = useMutation({
    mutationFn: () => deletePlot(plot.id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['plots'] }),
    onSettled: () => setConfirming(false),
  })
  return (
    <li className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="font-semibold">
            <span className="text-slate-500">{t('plot.number', { n: digits(String(plot.number), i18n.language) })}</span>{' '}
            {plot.name}
          </p>
          <p className="text-slate-600">{area(plot.area_decimal)}</p>
          <p className="text-sm text-slate-500">{plot.pump_name ?? t('plot.no_pump')}</p>
        </div>
        {plot.is_default && <Badge tone="green">{t('plot.default')}</Badge>}
      </div>
      {remove.isError && <p role="alert" className="mt-2 text-sm text-red-700">{errorMessage(t, remove.error)}</p>}
      <div className="mt-3 flex flex-wrap gap-2">
        {confirming ? (
          <>
            <span className="self-center text-sm text-slate-700">{t('plot.confirm_delete')}</span>
            <Button variant="danger" onClick={() => remove.mutate()} disabled={remove.isPending}>{t('common.yes_delete')}</Button>
            <Button variant="secondary" onClick={() => setConfirming(false)}>{t('common.cancel')}</Button>
          </>
        ) : (
          <>
            <Button variant="secondary" onClick={onEdit}>{t('common.edit')}</Button>
            <Button variant="danger" onClick={() => setConfirming(true)}>{t('common.delete')}</Button>
          </>
        )}
      </div>
    </li>
  )
}

export default function Plots() {
  const { t } = useTranslation()
  const plots = useQuery({ queryKey: ['plots'], queryFn: listPlots })
  const [editing, setEditing] = useState<Plot | 'new' | null>(null)
  const list = plots.data?.results ?? []

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-bold text-emerald-800">{t('plot.title')}</h1>
        {editing === null && list.length > 0 && <Button onClick={() => setEditing('new')}>+ {t('plot.add')}</Button>}
      </div>
      <p className="text-slate-600">{t('plot.intro')}</p>

      {editing !== null && (
        <PlotForm key={editing === 'new' ? 'new' : editing.id} plot={editing === 'new' ? null : editing}
                  onDone={() => setEditing(null)} />
      )}

      {plots.isPending && <SkeletonList />}
      {plots.isError && <p className="text-red-700">{errorMessage(t, plots.error)}</p>}
      {plots.data && list.length === 0 && editing === null && (
        <EmptyState title={t('plot.empty_title')} action={<Button onClick={() => setEditing('new')}>+ {t('plot.add')}</Button>}>
          {t('plot.empty_body')}
        </EmptyState>
      )}
      {list.length > 0 && (
        <ul className="grid gap-3 md:grid-cols-2">
          {list.map((p) => <PlotRow key={p.id} plot={p} onEdit={() => setEditing(p)} />)}
        </ul>
      )}
    </div>
  )
}
