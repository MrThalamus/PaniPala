import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { createPump, getPump, listPumps, pumpSlots, updatePump } from '../../api/endpoints.ts'
import { errorMessage, fieldErrors } from '../../api/errors.ts'
import type { BillingMode, PowerSource, Pump, PumpInput, SlotMinutes } from '../../api/types.ts'
import SlotGrid from '../../components/SlotGrid.tsx'
import Badge from '../../components/ui/Badge.tsx'
import Button from '../../components/ui/Button.tsx'
import Card from '../../components/ui/Card.tsx'
import Input from '../../components/ui/Input.tsx'
import Segmented from '../../components/ui/Segmented.tsx'
import Select from '../../components/ui/Select.tsx'
import Spinner from '../../components/ui/Spinner.tsx'
import { digits, num, taka, timeRange, todayDhaka } from '../../i18n/format.ts'
import { seasonTotal, splitInstallments } from '../../lib/billing.ts'

interface FormState {
  name: string
  village: string
  upazila: string
  district: string
  power_source: PowerSource
  hourly_rate: string
  billing_mode: BillingMode
  bigha_rate: string
  installments: 1 | 2 | 3
  slot_minutes: SlotMinutes
  open_time: string
  close_time: string
  season_start: string
  season_end: string
  is_active: boolean
}

const EMPTY: FormState = {
  name: '', village: '', upazila: '', district: '', power_source: 'electric', hourly_rate: '',
  billing_mode: 'hourly', bigha_rate: '', installments: 1,
  slot_minutes: 120, open_time: '06:00', close_time: '18:00', season_start: '', season_end: '', is_active: true,
}

const fromPump = (p: Pump): FormState => ({
  name: p.name, village: p.village, upazila: p.upazila, district: p.district, power_source: p.power_source,
  hourly_rate: String(p.hourly_rate), billing_mode: p.billing_mode, bigha_rate: p.bigha_rate ? String(p.bigha_rate) : '',
  installments: p.installments, slot_minutes: p.slot_minutes, open_time: p.open_time, close_time: p.close_time,
  season_start: p.season_start, season_end: p.season_end, is_active: p.is_active,
})

const toInput = (f: FormState): PumpInput => ({
  ...f,
  name: f.name.trim(),
  village: f.village.trim(),
  upazila: f.upazila.trim(),
  district: f.district.trim(),
  hourly_rate: Number(f.hourly_rate),
  bigha_rate: f.bigha_rate ? Number(f.bigha_rate) : null,
})

/** "3 bigha = ৳4500, 2 installments of ৳2250" for the per-bigha settings. */
function BighaExample({ rate, installments }: { rate: number; installments: 1 | 2 | 3 }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  if (!Number.isInteger(rate) || rate < 1) return null
  const total = seasonTotal(99, rate)
  return (
    <p className="mt-3 rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-900">
      {t('pump.bigha_example', {
        total: taka(total, lang), n: num(installments, lang), first: taka(splitInstallments(total, installments)[0], lang),
      })}
    </p>
  )
}

const toMinutes = (hhmm: string) => {
  const [h, m] = hhmm.split(':').map(Number)
  return Number.isFinite(h) && Number.isFinite(m) ? h * 60 + m : NaN
}
const toHHMM = (mins: number) => `${String(Math.floor(mins / 60)).padStart(2, '0')}:${String(mins % 60).padStart(2, '0')}`

/** Same rule as the backend: slot n starts at open + (n-1)*slot_minutes; never crosses close. */
export function previewSlots(open: string, close: string, slotMinutes: number) {
  const o = toMinutes(open)
  const c = toMinutes(close)
  if (!Number.isFinite(o) || !Number.isFinite(c) || c <= o) return []
  const count = Math.floor((c - o) / slotMinutes)
  return Array.from({ length: count }, (_, i) => ({
    start: toHHMM(o + i * slotMinutes),
    end: toHHMM(o + (i + 1) * slotMinutes),
  }))
}

function MyPumps({ currentId }: { currentId?: number }) {
  const { t } = useTranslation()
  const pumps = useQuery({ queryKey: ['pumps'], queryFn: () => listPumps() })
  const list = pumps.data?.results ?? []
  if (list.length === 0) return null
  return (
    <Card title={t('pump.my_pumps')}>
      <ul className="divide-y divide-slate-100">
        {list.map((p) => (
          <li key={p.id} className="flex items-center justify-between gap-2 py-2">
            <div className="min-w-0">
              <p className="truncate font-medium">{p.name}</p>
              <p className="truncate text-sm text-slate-500">{p.village}, {p.upazila}</p>
            </div>
            {p.id === currentId ? (
              <Badge tone="green">{t('pump.editing')}</Badge>
            ) : (
              <Link to={`/o/pumps/${p.id}`} className="inline-flex min-h-11 items-center font-semibold text-emerald-700">
                {t('common.edit')}
              </Link>
            )}
          </li>
        ))}
      </ul>
      {currentId && (
        <Link to="/o/pumps/new" className="mt-2 inline-flex min-h-11 items-center font-semibold text-emerald-700">
          + {t('pump.add_another')}
        </Link>
      )}
    </Card>
  )
}

function DaySlots({ pumpId }: { pumpId: number }) {
  const { t } = useTranslation()
  const [day, setDay] = useState(todayDhaka())
  const slots = useQuery({ queryKey: ['pumps', pumpId, 'slots', day], queryFn: () => pumpSlots(pumpId, day), enabled: !!day })
  return (
    <Card title={t('pump.slots_on_day')}>
      <Input label={t('pump.pick_date')} type="date" value={day} onChange={(e) => setDay(e.target.value)} className="mb-3 sm:max-w-xs" />
      {slots.isPending && <Spinner />}
      {slots.isError && <p className="text-red-700">{errorMessage(t, slots.error)}</p>}
      {slots.data && <SlotGrid slots={slots.data.slots} />}
    </Card>
  )
}

export default function PumpForm() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const navigate = useNavigate()
  const location = useLocation()
  const qc = useQueryClient()
  const params = useParams()
  const pumpId = params.id ? Number(params.id) : undefined
  const isEdit = pumpId !== undefined

  const existing = useQuery({ queryKey: ['pumps', pumpId], queryFn: () => getPump(pumpId!), enabled: isEdit })
  const [form, setForm] = useState<FormState>(EMPTY)
  const [loadedId, setLoadedId] = useState<number | null>(null)
  const justCreated = (location.state as { created?: boolean } | null)?.created === true

  useEffect(() => {
    if (existing.data && loadedId !== existing.data.id) {
      setForm(fromPump(existing.data))
      setLoadedId(existing.data.id)
    }
    if (!isEdit && loadedId !== null) {
      setForm(EMPTY)
      setLoadedId(null)
    }
  }, [existing.data, isEdit, loadedId])

  const save = useMutation({
    mutationFn: () => (isEdit ? updatePump(pumpId!, toInput(form)) : createPump(toInput(form))),
    onSuccess: (pump) => {
      qc.invalidateQueries({ queryKey: ['pumps'] })
      if (!isEdit) navigate(`/o/pumps/${pump.id}`, { replace: true, state: { created: true } })
      else setForm(fromPump(pump))
    },
  })

  const errors = fieldErrors(t, save.error)
  const preview = useMemo(() => previewSlots(form.open_time, form.close_time, form.slot_minutes),
    [form.open_time, form.close_time, form.slot_minutes])
  const set = <K extends keyof FormState>(key: K, value: FormState[K]) => setForm((f) => ({ ...f, [key]: value }))

  if (isEdit && existing.isPending) return <Spinner />
  if (isEdit && existing.isError) return <p className="text-red-700">{errorMessage(t, existing.error)}</p>

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    save.mutate()
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-emerald-800">{isEdit ? t('pump.edit_title') : t('pump.new_title')}</h1>
      {!isEdit && <p className="text-slate-600">{t('pump.new_intro')}</p>}
      {(justCreated || (save.isSuccess && isEdit)) && (
        <p className="rounded-lg bg-emerald-50 px-3 py-2 text-emerald-900" aria-live="polite">
          {justCreated && !save.isSuccess ? t('pump.created') : t('common.saved')}
        </p>
      )}

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <form onSubmit={onSubmit} noValidate className="space-y-4">
          <Card title={t('pump.section_place')}>
            <div className="grid gap-3 sm:grid-cols-2">
              <Input label={t('pump.name')} value={form.name} maxLength={80} required className="sm:col-span-2"
                     onChange={(e) => set('name', e.target.value)} error={errors.name} placeholder={t('pump.name_placeholder')} />
              <Input label={t('pump.village')} value={form.village} maxLength={60}
                     onChange={(e) => set('village', e.target.value)} error={errors.village} />
              <Input label={t('pump.upazila')} value={form.upazila} maxLength={60}
                     onChange={(e) => set('upazila', e.target.value)} error={errors.upazila} />
              <Input label={t('pump.district')} value={form.district} maxLength={60} hint={t('common.optional')}
                     onChange={(e) => set('district', e.target.value)} error={errors.district} />
              <Segmented label={t('pump.power_source')} value={form.power_source} onChange={(v) => set('power_source', v)}
                         options={[{ value: 'electric', label: t('power.electric') }, { value: 'diesel', label: t('power.diesel') }]} />
            </div>
          </Card>

          <Card title={t('pump.section_billing')}>
            <Segmented label={t('billing.mode_label')} value={form.billing_mode} onChange={(v) => set('billing_mode', v)}
                       disabled={existing.data?.billing_mode_locked}
                       options={[{ value: 'hourly', label: t('billing.mode.hourly') },
                                 { value: 'per_bigha', label: t('billing.mode.per_bigha') }]} />
            <p className="mt-2 text-sm text-slate-600">
              {form.billing_mode === 'per_bigha' ? t('pump.mode_bigha_hint') : t('pump.mode_hourly_hint')}
            </p>
            {existing.data?.billing_mode_locked && (
              <p className="mt-2 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">{t('pump.billing_locked')}</p>
            )}
            {errors.billing_mode && <p className="mt-2 text-sm text-red-700">{errors.billing_mode}</p>}
            {form.billing_mode === 'per_bigha' && (
              <>
                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  <Input label={t('pump.bigha_rate')} type="number" inputMode="numeric" min={1} max={20000} step={1}
                         value={form.bigha_rate} onChange={(e) => set('bigha_rate', e.target.value)} error={errors.bigha_rate}
                         hint={isEdit ? t('pump.new_rate_hint') : t('pump.bigha_rate_hint')} />
                  <Segmented label={t('pump.installments')} value={form.installments} onChange={(v) => set('installments', v)}
                             options={([1, 2, 3] as const).map((n) => ({ value: n, label: digits(String(n), lang) }))} />
                </div>
                {errors.installments && <p className="mt-2 text-sm text-red-700">{errors.installments}</p>}
                <BighaExample rate={Number(form.bigha_rate)} installments={form.installments} />
              </>
            )}
          </Card>

          <Card title={t('pump.section_rate')}>
            <div className="grid gap-3 sm:grid-cols-2">
              <Input label={t('pump.hourly_rate')} type="number" inputMode="numeric" min={1} max={2000} step={1}
                     value={form.hourly_rate} onChange={(e) => set('hourly_rate', e.target.value)} error={errors.hourly_rate}
                     hint={form.billing_mode === 'per_bigha' ? t('pump.hourly_rate_unused')
                       : isEdit ? t('pump.rate_lock_hint') : t('pump.rate_hint')} />
              <Select label={t('pump.slot_minutes')} value={form.slot_minutes} error={errors.slot_minutes}
                      onChange={(e) => set('slot_minutes', Number(e.target.value) as SlotMinutes)}>
                {[60, 90, 120, 180].map((m) => (
                  <option key={m} value={m}>{t('pump.minutes', { n: num(m, lang) })}</option>
                ))}
              </Select>
              <Input label={t('pump.open_time')} type="time" value={form.open_time} error={errors.open_time}
                     onChange={(e) => set('open_time', e.target.value)} />
              <Input label={t('pump.close_time')} type="time" value={form.close_time} error={errors.close_time}
                     onChange={(e) => set('close_time', e.target.value)} />
            </div>
          </Card>

          <Card title={t('pump.section_season')}>
            <div className="grid gap-3 sm:grid-cols-2">
              <Input label={t('pump.season_start')} type="date" value={form.season_start} error={errors.season_start}
                     onChange={(e) => set('season_start', e.target.value)} />
              <Input label={t('pump.season_end')} type="date" value={form.season_end} error={errors.season_end}
                     onChange={(e) => set('season_end', e.target.value)} />
            </div>
            {isEdit && (
              <label className="mt-4 flex min-h-11 items-center gap-3">
                <input type="checkbox" className="h-5 w-5 accent-emerald-700" checked={form.is_active}
                       onChange={(e) => set('is_active', e.target.checked)} />
                <span>{t('pump.is_active')}</span>
              </label>
            )}
          </Card>

          {save.isError && !Object.keys(errors).length && (
            <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-red-800">{errorMessage(t, save.error)}</p>
          )}
          {Object.keys(errors).length > 0 && (
            <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-red-800">{t('error.validation_error')}</p>
          )}
          <Button type="submit" block disabled={save.isPending}>
            {save.isPending ? t('common.loading') : isEdit ? t('common.save') : t('pump.create')}
          </Button>
        </form>

        <div className="space-y-4">
          <Card title={t('pump.preview_title')}>
            <p className="mb-2 text-slate-700">
              {t('pump.slot_count', { count: preview.length, n: num(preview.length, lang) })}
              {form.billing_mode === 'per_bigha' && Number(form.bigha_rate) > 0 && (
                <> · {t('billing.per_bigha', { rate: taka(Number(form.bigha_rate), lang) })}</>
              )}
              {form.billing_mode === 'hourly' && form.hourly_rate && Number(form.hourly_rate) > 0 && (
                <> · {t('pump.per_hour', { amount: taka(Number(form.hourly_rate), lang) })}</>
              )}
            </p>
            {preview.length === 0 ? (
              <p className="text-sm text-red-700">{t('field_error.too_short_for_slot')}</p>
            ) : (
              <ol className="grid grid-cols-2 gap-1.5 text-sm">
                {preview.map((s, i) => (
                  <li key={s.start} className="rounded-lg bg-slate-50 px-2 py-1.5">
                    <span className="text-slate-500">{digits(String(i + 1), lang)}.</span> {timeRange(s.start, s.end, lang)}
                  </li>
                ))}
              </ol>
            )}
          </Card>
          <MyPumps currentId={pumpId} />
        </div>
      </div>

      {isEdit && pumpId && <DaySlots pumpId={pumpId} />}
    </div>
  )
}
