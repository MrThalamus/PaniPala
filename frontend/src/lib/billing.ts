// Port of backend/apps/billing/engine.py. Pure functions; both run shared/billing_cases.json.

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
