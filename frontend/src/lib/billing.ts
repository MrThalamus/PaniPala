// Port of backend/apps/billing/engine.py. Pure functions; both run shared/billing_cases.json
// and shared/season_cases.json.

export type EvType = 'start' | 'pause' | 'resume' | 'stop'

export interface Ev {
  type: EvType | string
  at: Date | string
  reason?: string
}

export interface BillCalc {
  run_seconds: number
  paused_seconds: number
  billed_minutes: number
  amount_taka: number
  runs: [Date, Date][]
  pauses: [Date, Date, string][]
}

export type LiveStatus = 'not_started' | 'running' | 'paused' | 'stopped'

export interface LiveState {
  status: LiveStatus
  run_seconds: number
  paused_seconds: number
  current_pause_seconds: number
  makeup_seconds: number
  expected_end: Date
  overrun_seconds: number
  pause_limit_exceeded: boolean
}

export const MAX_MAKEUP_SECONDS = 3600 // R5
export const PAUSE_LIMIT_SECONDS = 3600 // R5

/** R2: taka for `minutes` at `rate` taka/hour, integer half-up. 90 min x 100 = 150. */
export function amountFor(minutes: number, rate: number): number {
  return Math.floor((minutes * rate + 30) / 60)
}

const toDate = (d: Date | string) => (d instanceof Date ? d : new Date(d))

interface Walk {
  state: LiveStatus
  runs: [Date, Date][]
  pauses: [Date, Date, string][]
  since: Date | null
  reason: string
}

function walk(events: Ev[]): Walk {
  const w: Walk = { state: 'not_started', runs: [], pauses: [], since: null, reason: '' }
  let last: Date | null = null
  for (const ev of events) {
    const at = toDate(ev.at)
    if (last && at < last) throw new Error('events are not in time order')
    last = at
    switch (ev.type) {
      case 'start':
        if (w.state !== 'not_started') throw new Error('start must be the first event and occur once')
        w.state = 'running'
        w.since = at
        break
      case 'pause':
        if (w.state !== 'running') throw new Error(`cannot pause while ${w.state}`)
        w.runs.push([w.since!, at])
        w.state = 'paused'
        w.since = at
        w.reason = ev.reason ?? ''
        break
      case 'resume':
        if (w.state !== 'paused') throw new Error(`cannot resume while ${w.state}`)
        w.pauses.push([w.since!, at, w.reason])
        w.state = 'running'
        w.since = at
        w.reason = ''
        break
      case 'stop':
        if (w.state === 'running') w.runs.push([w.since!, at])
        else if (w.state === 'paused') w.pauses.push([w.since!, at, w.reason])
        else throw new Error(`cannot stop while ${w.state}`)
        w.state = 'stopped'
        w.since = null
        w.reason = ''
        break
      default:
        throw new Error(`unknown event type ${ev.type}`)
    }
  }
  return w
}

const totalMs = (intervals: [Date, Date, ...unknown[]][]) =>
  intervals.reduce((sum, iv) => sum + (iv[1].getTime() - iv[0].getTime()), 0)

const secs = (ms: number) => Math.max(0, Math.floor(ms / 1000))

/** R1/R2: bill run time only, whole minutes rounded down; amount half-up. */
export function computeBill(events: Ev[], rate: number): BillCalc {
  if (events.length === 0 || events[0].type !== 'start') throw new Error('events must start with start')
  const w = walk(events)
  if (w.state !== 'stopped') throw new Error('events must end with stop')
  const run_seconds = secs(totalMs(w.runs))
  const billed_minutes = Math.floor(run_seconds / 60)
  return {
    run_seconds,
    paused_seconds: secs(totalMs(w.pauses)),
    billed_minutes,
    amount_taka: amountFor(billed_minutes, rate),
    runs: w.runs,
    pauses: w.pauses,
  }
}

export function liveState(events: Ev[], now: Date, _slotStart: Date | string, slotEnd: Date | string): LiveState {
  const w = events.length ? walk(events) : { state: 'not_started' as LiveStatus, runs: [], pauses: [], since: null, reason: '' }
  let runMs = totalMs(w.runs)
  let pausedMs = totalMs(w.pauses)
  let currentPauseMs = 0
  if (w.state === 'running' && w.since) runMs += Math.max(0, now.getTime() - w.since.getTime())
  if (w.state === 'paused' && w.since) {
    currentPauseMs = Math.max(0, now.getTime() - w.since.getTime())
    pausedMs += currentPauseMs
  }
  const paused_seconds = secs(pausedMs)
  const current_pause_seconds = secs(currentPauseMs)
  const makeup_seconds = Math.min(paused_seconds, MAX_MAKEUP_SECONDS)
  const expected_end = new Date(toDate(slotEnd).getTime() + makeup_seconds * 1000)
  const active = w.state === 'running' || w.state === 'paused'
  return {
    status: w.state,
    run_seconds: secs(runMs),
    paused_seconds,
    current_pause_seconds,
    makeup_seconds,
    expected_end,
    overrun_seconds: active ? secs(now.getTime() - expected_end.getTime()) : 0,
    pause_limit_exceeded: current_pause_seconds > PAUSE_LIMIT_SECONDS,
  }
}

// --- per-bigha season billing (docs/BIGHA_MODE.md R15-R17) ---------------------------------------------

export const BIGHA_DECIMALS = 33 // 1 bigha = 33 decimal
const MAX_INSTALLMENTS = 3

function checkN(n: number) {
  if (!Number.isInteger(n) || n < 1 || n > MAX_INSTALLMENTS) throw new Error(`installments must be 1..${MAX_INSTALLMENTS}`)
}

/** R15: area (decimal) x rate (taka per bigha) / 33, integer half-up. 99 dec x 1500 = 4500. */
export function seasonTotal(areaDecimal: number, bighaRate: number): number {
  if (areaDecimal < 1) throw new Error('area_decimal must be >= 1')
  if (bighaRate < 1) throw new Error('bigha_rate must be >= 1')
  return Math.floor((areaDecimal * bighaRate + Math.floor(BIGHA_DECIMALS / 2)) / BIGHA_DECIMALS)
}

/** R15: installments 1..n-1 get total / n (rounded down), the last one gets the rest. */
export function splitInstallments(total: number, n: number): number[] {
  checkN(n)
  if (total < 0) throw new Error('total must be >= 0')
  const base = Math.floor(total / n)
  return [...Array(n - 1).fill(base), total - base * (n - 1)]
}

/** R17: a non-last installment k is split(total, n)[k-1]; the last one keeps the season equal to `total`. */
export function installmentAmount(total: number, n: number, k: number, earlierAmounts: number[]): number {
  checkN(n)
  if (k < 1 || k > n) throw new Error(`installment ${k} out of range 1..${n}`)
  if (k < n) return splitInstallments(total, n)[k - 1]
  return Math.max(0, total - earlierAmounts.reduce((a, b) => a + b, 0))
}

/** R16: installment k is due season_start + floor((k-1) * season_days / n) days (YYYY-MM-DD in and out). */
export function installmentDueDates(seasonStart: string, seasonEnd: string, n: number): string[] {
  checkN(n)
  const start = Date.parse(`${seasonStart}T00:00:00Z`)
  const end = Date.parse(`${seasonEnd}T00:00:00Z`)
  if (end < start) throw new Error('season_end must not be before season_start')
  const seasonDays = Math.round((end - start) / 86_400_000) + 1
  return Array.from({ length: n }, (_, i) =>
    new Date(start + Math.floor((i * seasonDays) / n) * 86_400_000).toISOString().slice(0, 10))
}
