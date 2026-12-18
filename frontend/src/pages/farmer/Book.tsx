import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { ApiError } from '../../api/client.ts'
import { createBooking, listAgreements, listPlots, listPumps, pumpSlots } from '../../api/endpoints.ts'
import { errorMessage, fieldErrors } from '../../api/errors.ts'
import type { Plot, Pump } from '../../api/types.ts'
import SlotGrid from '../../components/SlotGrid.tsx'
import Button from '../../components/ui/Button.tsx'
import Card from '../../components/ui/Card.tsx'
import EmptyState from '../../components/ui/EmptyState.tsx'
import Select from '../../components/ui/Select.tsx'
import Spinner from '../../components/ui/Spinner.tsx'
import { addDays, date as fmtDate, dayParts, digits, num, taka, timeRange, todayDhaka } from '../../i18n/format.ts'
import { useAreaText, useRateLabel } from '../../lib/area.ts'
import { seasonTotal } from '../../lib/billing.ts'

const WINDOW_DAYS = 14 // today .. today+14 (MASTER_PROMPT section 5)

function Step({ n, title, children }: { n: number; title: string; children: ReactNode }) {
  const { i18n } = useTranslation()
  return (
    <Card title={
      <span className="flex items-center gap-2">
        <span className="flex h-7 w-7 items-center justify-center rounded-full bg-emerald-700 text-sm font-bold text-white">
          {digits(String(n), i18n.language)}
        </span>
        {title}
      </span>
    }>
      {children}
    </Card>
  )
}

function DateStrip({ value, onChange }: { value: string; onChange: (d: string) => void }) {
  const { t, i18n } = useTranslation()
  const today = todayDhaka()
  const days = useMemo(() => Array.from({ length: WINDOW_DAYS + 1 }, (_, i) => addDays(today, i)), [today])
  return (
    <div className="-mx-1 overflow-x-auto pb-1 md:overflow-visible" role="radiogroup" aria-label={t('book.date')}>
      <div className="flex gap-2 px-1 md:flex-wrap">
        {days.map((d, i) => {
          const p = dayParts(d, i18n.language)
          const active = d === value
          return (
            <button key={d} type="button" role="radio" aria-checked={active} onClick={() => onChange(d)}
                    aria-label={fmtDate(d, i18n.language)}
                    className={`flex min-h-16 w-16 shrink-0 flex-col items-center justify-center rounded-xl border-2 ${
                      active ? 'border-emerald-700 bg-emerald-700 text-white' : 'border-slate-200 bg-white text-slate-800'}`}>
              <span className="text-xs">{i === 0 ? t('book.today') : p.weekday}</span>
              <span className="text-lg font-bold leading-tight">{p.day}</span>
              <span className="text-xs">{p.month}</span>
            </button>
          )
        })}
      </div>
    </div>
  )
}

/** Per-bigha pump: what this plot will cost for the season, or that it is already in the season plan. */
function SeasonCharge({ pump, plot }: { pump: Pump; plot: Plot | null }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const areaText = useAreaText()
  const agreements = useQuery({
    queryKey: ['agreements', 'pump', pump.id],
    queryFn: () => listAgreements({ pump: pump.id, status: 'active' }),
  })
  if (!plot) return null
  const existing = agreements.data?.results.find((a) => a.plot.id === plot.id && a.season_start === pump.season_start)
  let text: string
  if (existing) {
    text = t('season.preview_existing', { total: taka(existing.total_taka, lang) })
  } else if (!pump.bigha_rate) {
    text = t('season.preview_no_rate')
  } else if (plot.area_decimal < 1) {
    text = t('error.plot_area_missing')
  } else {
    text = t('season.preview_new', {
      area: areaText(plot.area_decimal), rate: taka(pump.bigha_rate, lang),
      total: taka(seasonTotal(plot.area_decimal, pump.bigha_rate), lang), n: num(pump.installments, lang),
    })
  }
  return (
    <div className="mt-3 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-emerald-900" aria-live="polite">
      <p className="text-sm font-semibold">{t('season.preview_title')}</p>
      <p>{text}</p>
    </div>
  )
}

function pickDefaults(plots: Plot[], pumps: Pump[]) {
  const def = plots.find((p) => p.is_default) ?? plots[0]
  const pumpId = def?.pump_id && pumps.some((p) => p.id === def.pump_id) ? def.pump_id : pumps[0]?.id ?? null
  return { pumpId, plotId: def?.id ?? null }
}

export default function Book() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const navigate = useNavigate()
  const qc = useQueryClient()
  const plots = useQuery({ queryKey: ['plots'], queryFn: listPlots })
  const pumps = useQuery({ queryKey: ['pumps'], queryFn: () => listPumps() })

  const [pumpId, setPumpId] = useState<number | null>(null)
  const [plotId, setPlotId] = useState<number | null>(null)
  const [day, setDay] = useState(todayDhaka())
  const [slotNo, setSlotNo] = useState<number | null>(null)

  const plotList = plots.data?.results ?? []
  const pumpList = pumps.data?.results ?? []
  const pump = pumpList.find((p) => p.id === pumpId) ?? null
  const rateLabel = useRateLabel()

  useEffect(() => {
    if (pumpId === null && plots.data && pumps.data) {
      const d = pickDefaults(plots.data.results, pumps.data.results)
      setPumpId(d.pumpId)
      setPlotId(d.plotId)
    }
  }, [plots.data, pumps.data, pumpId])

  const slots = useQuery({
    queryKey: ['pumps', pumpId, 'slots', day],
    queryFn: () => pumpSlots(pumpId!, day),
    enabled: pumpId !== null,
  })

  const book = useMutation({
    mutationFn: () => createBooking({ pump_id: pumpId!, plot_id: plotId!, date: day, slot_no: slotNo! }),
    onSuccess: (b) => {
      qc.invalidateQueries({ queryKey: ['bookings'] })
      navigate(`/f/bookings/${b.id}`, { state: { created: true } })
    },
    onError: (err) => {
      if (err instanceof ApiError && err.code === 'slot_taken') {
        setSlotNo(null)
        slots.refetch()
      }
    },
  })

  if (plots.isPending || pumps.isPending) return <Spinner />
  if (plots.isError || pumps.isError) return <p className="text-red-700">{errorMessage(t, plots.error ?? pumps.error)}</p>

  if (plotList.length === 0) {
    return (
      <EmptyState title={t('book.need_plot_title')}
                  action={<Link to="/f/plots" className="inline-flex min-h-11 items-center rounded-lg bg-emerald-700 px-4 font-semibold text-white">{t('plot.add')}</Link>}>
        {t('book.need_plot_body')}
      </EmptyState>
    )
  }

  const changePump = (id: number) => {
    setPumpId(id)
    setSlotNo(null)
    const forPump = plotList.find((p) => p.pump_id === id)
    if (forPump) setPlotId(forPump.id)
  }

  const selectedSlot = slots.data?.slots.find((s) => s.slot_no === slotNo) ?? null
  const fErrors = fieldErrors(t, book.error)
  const canSubmit = pump !== null && pump.plan_active && plotId !== null && selectedSlot !== null && !book.isPending

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-emerald-800">{t('book.title')}</h1>

      <Step n={1} title={t('book.pump')}>
        <Select label={t('book.pump')} value={pumpId ?? ''} onChange={(e) => changePump(Number(e.target.value))}>
          {pumpList.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name} — {p.village} · {rateLabel(p)}{p.plan_active ? '' : ` (${t('book.pump_paused')})`}
            </option>
          ))}
        </Select>
        {pump && (
          <p className="mt-2 text-sm text-slate-600">
            {pump.billing_mode === 'per_bigha' && pump.bigha_rate
              ? t('book.pump_info_bigha', { rate: taka(pump.bigha_rate, lang), owner: pump.owner.name })
              : t('book.pump_info', { rate: taka(pump.hourly_rate, lang), owner: pump.owner.name })}
          </p>
        )}
        {pump && !pump.plan_active && (
          <p className="mt-2 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">{t('book.pump_paused_body')}</p>
        )}
      </Step>

      <Step n={2} title={t('book.date')}>
        <DateStrip value={day} onChange={(d) => { setDay(d); setSlotNo(null) }} />
        {fErrors.date && <p className="mt-2 text-sm text-red-700">{fErrors.date}</p>}
      </Step>

      <Step n={3} title={t('book.slot')}>
        {slots.isPending && <Spinner />}
        {slots.isError && <p className="text-red-700">{errorMessage(t, slots.error)}</p>}
        {slots.data && (
          slots.data.slots.every((s) => s.state !== 'free') ? (
            <>
              <SlotGrid slots={slots.data.slots} />
              <p className="mt-3 text-slate-600">{t('book.no_free_slot')}</p>
            </>
          ) : (
            <SlotGrid slots={slots.data.slots} selected={slotNo} onSelect={(s) => setSlotNo(s.slot_no)} />
          )
        )}
      </Step>

      <Step n={4} title={t('book.plot')}>
        <Select label={t('book.plot')} value={plotId ?? ''} onChange={(e) => setPlotId(Number(e.target.value))}>
          {plotList.map((p) => (
            <option key={p.id} value={p.id}>{p.name}{p.is_default ? ` (${t('plot.default')})` : ''}</option>
          ))}
        </Select>
        {pump?.billing_mode === 'per_bigha' && (
          <SeasonCharge pump={pump} plot={plotList.find((p) => p.id === plotId) ?? null} />
        )}
      </Step>

      <Card className="border-emerald-200 bg-emerald-50/50">
        {selectedSlot && pump ? (
          <p className="mb-3 text-slate-800">
            {t('book.summary', {
              pump: pump.name,
              date: fmtDate(day, lang),
              time: timeRange(selectedSlot.start, selectedSlot.end, lang),
            })}
          </p>
        ) : (
          <p className="mb-3 text-slate-600">{t('book.choose_slot_hint')}</p>
        )}
        {book.isError && (
          <p role="alert" className="mb-3 rounded-lg bg-red-50 px-3 py-2 text-red-800">
            {Object.keys(fErrors).length ? Object.values(fErrors)[0] : errorMessage(t, book.error)}
          </p>
        )}
        <Button block disabled={!canSubmit} onClick={() => book.mutate()}>
          {book.isPending ? t('common.loading') : t('book.submit')}
        </Button>
        <p className="mt-2 text-sm text-slate-600">{t('book.after_submit')}</p>
      </Card>
    </div>
  )
}
