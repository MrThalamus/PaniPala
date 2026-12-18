import { describe, expect, it } from 'vitest'
import type { Live } from '../api/types.ts'
import type { OutboxItem } from '../offline/db.ts'
import { applyQueued, newItem, queuedTurnEvents, sortForSync } from '../offline/outbox.ts'
import { isPersisted } from '../offline/persister.ts'

const t = (hhmm: string) => new Date(`2027-02-06T${hhmm}:00+06:00`)
const SLOT_START = '2027-02-06T06:00:00+06:00'
const SLOT_END = '2027-02-06T08:00:00+06:00'

function liveStartedAt0602(): Live {
  return {
    booking_id: 7, status: 'running', server_time: t('06:30').toISOString(), run_seconds: 28 * 60, paused_seconds: 0,
    current_pause_seconds: 0, makeup_seconds: 0, expected_end: SLOT_END, overrun_seconds: 0, queue_position: 0,
    events: [{ id: 1, type: 'start', reason: '', note: '', effective_time: t('06:02').toISOString(), source: 'app',
               clock_flag: false, actor_name: 'Rahim' }],
    locked_rate: 100, estimated_amount_taka: 47, billing_mode: 'hourly',
  }
}

const turn = (type: string, at: string, extra: Record<string, unknown> = {}) =>
  newItem('turn_event', { booking_id: 7, type, ...extra }, t(at))

describe('outbox ordering', () => {
  it('sorts by creation time, then by creation order', () => {
    const a = newItem('bill_accept', { bill_id: 1 }, t('07:00'))
    const b = newItem('bill_accept', { bill_id: 2 }, t('06:00'))
    const c = newItem('bill_accept', { bill_id: 3 }, t('06:00')) // same ms as b, created after it
    expect(sortForSync([a, c, b]).map((i) => i.payload.bill_id)).toEqual([2, 3, 1])
  })

  it('keeps only queued turn events of one booking, in order', () => {
    const items: OutboxItem[] = [
      turn('resume', '07:22'),
      turn('pause', '06:47', { reason: 'power_cut' }),
      { ...turn('stop', '08:00'), status: 'failed' },
      newItem('turn_event', { booking_id: 8, type: 'pause' }, t('06:50')),
      newItem('payment_record', { pump_id: 1 }, t('06:55')),
    ]
    expect(queuedTurnEvents(items, 7).map((i) => i.payload.type)).toEqual(['pause', 'resume'])
  })

  it('creates queued items with a client uuid and device time', () => {
    const item = newItem('bill_dispute', { bill_id: 3, claimed_minutes: 80 }, t('09:00'))
    expect(item.status).toBe('queued')
    expect(item.client_uuid).toMatch(/^[0-9a-f-]{36}$/)
    expect(item.device_time).toBe(t('09:00').toISOString())
  })
})

describe('applyQueued (state while offline)', () => {
  it('pause queued offline: timer stops and the pause counts as make-up time', () => {
    const live = applyQueued(liveStartedAt0602(), [turn('pause', '06:47', { reason: 'power_cut' })], t('07:00'),
      SLOT_START, SLOT_END)
    expect(live.status).toBe('paused')
    expect(live.run_seconds).toBe(45 * 60)
    expect(live.current_pause_seconds).toBe(13 * 60)
    expect(new Date(live.expected_end).getTime()).toBe(t('08:13').getTime())
    expect(live.events.map((e) => e.type)).toEqual(['start', 'pause'])
    expect(live.events[1].source).toBe('offline_sync')
  })

  it('pause + resume + stop queued: same numbers as the server bill (Karim, 90 min / Tk 150)', () => {
    const queued = [turn('pause', '06:47', { reason: 'power_cut' }), turn('resume', '07:22'), turn('stop', '08:07')]
    const live = applyQueued(liveStartedAt0602(), queued, t('08:10'), SLOT_START, SLOT_END)
    expect(live.status).toBe('stopped')
    expect(live.run_seconds).toBe(90 * 60)
    expect(live.estimated_amount_taka).toBe(150)
  })

  it('returns the snapshot unchanged when nothing is queued or the sequence is invalid', () => {
    const base = liveStartedAt0602()
    expect(applyQueued(base, [], t('07:00'), SLOT_START, SLOT_END)).toBe(base)
    expect(applyQueued(base, [turn('resume', '06:40')], t('07:00'), SLOT_START, SLOT_END)).toBe(base)
  })
})

describe('persisted query keys', () => {
  it('persists the offline read set only', () => {
    expect(isPersisted(['dashboard', 'farmer'])).toBe(true)
    expect(isPersisted(['bookings', 5, 'live'])).toBe(true)
    expect(isPersisted(['bills', 'list', 'all'])).toBe(true)
    expect(isPersisted(['ledger', 'mine'])).toBe(true)
    expect(isPersisted(['plots'])).toBe(true)
    expect(isPersisted(['pumps', 3, 'day', '2027-02-06'])).toBe(true)
    expect(isPersisted(['pumps'])).toBe(false)
    expect(isPersisted(['notifications'])).toBe(false)
    expect(isPersisted(['admin', 'stats'])).toBe(false)
  })
})
