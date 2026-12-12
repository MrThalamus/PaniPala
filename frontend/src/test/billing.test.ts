import { describe, expect, it } from 'vitest'
import cases from '../../../shared/billing_cases.json'
import { amountFor, computeBill, liveState, type Ev } from '../lib/billing.ts'

interface Case {
  name: string
  rate: number
  events: { type: string; at: string; reason?: string }[]
  expect: { run_seconds: number; paused_seconds: number; billed_minutes: number; amount_taka: number }
}

const all = cases as Case[]
const t = (hhmmss: string) => new Date(`2027-02-06T${hhmmss}+06:00`)

describe('shared billing cases (same file as backend)', () => {
  it('has the six required cases', () => {
    const names = all.map((c) => c.name)
    for (const n of ['karim_power_cut', 'no_pause', 'half_up', 'two_pauses', 'stop_while_paused', 'zero']) {
      expect(names).toContain(n)
    }
  })

  it.each(all.map((c) => [c.name, c] as const))('%s', (_name, c) => {
    const calc = computeBill(c.events, c.rate)
    expect({
      run_seconds: calc.run_seconds,
      paused_seconds: calc.paused_seconds,
      billed_minutes: calc.billed_minutes,
      amount_taka: calc.amount_taka,
    }).toEqual(c.expect)
  })
})

describe('amountFor', () => {
  it('rounds half up', () => {
    expect(amountFor(90, 100)).toBe(150)
    expect(amountFor(7, 90)).toBe(11)
    expect(amountFor(80, 100)).toBe(133)
    expect(amountFor(1, 29)).toBe(0)
  })
})

describe('invalid sequences', () => {
  const bad: [string, Ev[]][] = [
    ['empty', []],
    ['no stop', [{ type: 'start', at: t('06:00:00') }]],
    ['resume without pause', [{ type: 'start', at: t('06:00:00') }, { type: 'resume', at: t('06:10:00') }, { type: 'stop', at: t('07:00:00') }]],
    ['two starts', [{ type: 'start', at: t('06:00:00') }, { type: 'start', at: t('06:10:00') }, { type: 'stop', at: t('07:00:00') }]],
    ['backwards', [{ type: 'start', at: t('06:30:00') }, { type: 'stop', at: t('06:00:00') }]],
  ]
  it.each(bad)('%s throws', (_n, events) => {
    expect(() => computeBill(events, 100)).toThrow()
  })
})

describe('liveState', () => {
  const start = t('06:00:00')
  const end = t('08:00:00')

  it('not started', () => {
    const s = liveState([], t('05:50:00'), start, end)
    expect(s.status).toBe('not_started')
    expect(s.expected_end.getTime()).toBe(end.getTime())
  })

  it('paused: make-up and current pause', () => {
    const s = liveState([{ type: 'start', at: start }, { type: 'pause', at: t('06:45:00'), reason: 'power_cut' }],
      t('07:05:00'), start, end)
    expect(s.status).toBe('paused')
    expect(s.run_seconds).toBe(45 * 60)
    expect(s.current_pause_seconds).toBe(20 * 60)
    expect(s.expected_end.getTime()).toBe(t('08:20:00').getTime())
  })

  it('caps make-up at 60 min and flags the pause limit', () => {
    const ev: Ev[] = [{ type: 'start', at: start }, { type: 'pause', at: t('06:10:00'), reason: 'power_cut' }]
    expect(liveState(ev, t('07:10:00'), start, end).pause_limit_exceeded).toBe(false)
    expect(liveState(ev, t('07:10:01'), start, end).pause_limit_exceeded).toBe(true)
    expect(liveState(ev, t('08:40:00'), start, end).makeup_seconds).toBe(3600)
  })

  it('overrun while running', () => {
    const ev: Ev[] = [{ type: 'start', at: start }, { type: 'pause', at: t('06:30:00') }, { type: 'resume', at: t('06:40:00') }]
    const s = liveState(ev, t('08:25:00'), start, end)
    expect(s.overrun_seconds).toBe(15 * 60)
  })
})
