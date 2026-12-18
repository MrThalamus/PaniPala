// Server-side renders of the per-bigha UI (no DOM library needed): a season bill and the farmer's live view.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createElement as h, type ReactElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { I18nextProvider } from 'react-i18next'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { Bill, BookingDetail as BookingDetailType, Live } from '../api/types.ts'
import BillCard from '../components/BillCard.tsx'
import i18n from '../i18n/index.ts'
import BookingDetail from '../pages/farmer/BookingDetail.tsx'

const t = i18n.getFixedT('bn')

function render(el: ReactElement, cache: [unknown[], unknown][] = [], path = '/') {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
  for (const [key, data] of cache) qc.setQueryData(key, data)
  return renderToStaticMarkup(
    h(I18nextProvider, { i18n }, h(QueryClientProvider, { client: qc }, h(MemoryRouter, { initialEntries: [path] }, el))))
}

const seasonBill: Bill = {
  id: 7, code: 'AB23', booking_id: null, booking_code: null, pump: { id: 1, name: 'পাম্প ২' },
  farmer: { id: 3, name: 'Salma', phone: '8801412000003' }, date: '2027-02-05', slot_no: null, run_seconds: 0,
  paused_seconds: 0, billed_minutes: 0, original_minutes: 0, rate: 1500, amount_taka: 2250, original_amount_taka: 2250,
  status: 'pending', claimed_minutes: null, dispute_reason: '', owner_note: '', issued_at: '2027-02-05T10:00:00+06:00',
  responded_at: null, clock_flag: false, is_paid: false, auto_accept_at: null, events: [], kind: 'season',
  agreement_id: 1, installment_no: 1, installment_count: 2, area_decimal: 99, claimed_area_decimal: null,
  due_date: '2026-12-01', season_total_taka: 4500,
}

describe('season bill card', () => {
  it('shows the installment and the area formula, not minutes', () => {
    const html = render(h(BillCard, { bill: seasonBill }))
    expect(html).toContain(t('season.installment', { k: '১', n: '২' }))
    expect(html).toContain('৳৪,৫০০')
    expect(html).toContain('৳২,২৫০')
    expect(html).not.toContain(t('bill.run_time'))
  })
})

function booking(mode: 'hourly' | 'per_bigha'): BookingDetailType {
  return {
    id: 5, code: 'K4P1', pump: { id: 1, name: 'পাম্প ২' }, farmer: { id: 3, name: 'Salma', phone: '8801412000003' },
    plot: { id: 2, name: 'দক্ষিণ জমি', area_decimal: 99 }, date: '2027-02-06', slot_no: 1,
    slot_start: '2027-02-06T06:00:00+06:00', slot_end: '2027-02-06T08:00:00+06:00', status: 'running',
    locked_rate: mode === 'hourly' ? 100 : null, removal_reason: '', source: 'app', is_priority: false,
    started_at: '2027-02-06T06:00:00+06:00', ended_at: null, bill_id: null, created_at: '2027-02-05T10:00:00+06:00',
    billing_mode: mode, agreement_id: mode === 'per_bigha' ? 1 : null, run_seconds: null, paused_seconds: null,
    season_preview: null, events: [],
  }
}

function live(mode: 'hourly' | 'per_bigha'): Live {
  return {
    booking_id: 5, status: 'running', server_time: '2027-02-06T06:30:00+06:00', run_seconds: 1800, paused_seconds: 0,
    current_pause_seconds: 0, makeup_seconds: 0, expected_end: '2027-02-06T08:00:00+06:00', overrun_seconds: 0,
    queue_position: 0, events: [], locked_rate: mode === 'hourly' ? 100 : null,
    estimated_amount_taka: mode === 'hourly' ? 50 : null, billing_mode: mode,
  }
}

const renderLive = (mode: 'hourly' | 'per_bigha') => render(
  h(Routes, null, h(Route, { path: '/f/bookings/:id', element: h(BookingDetail) })),
  [[['bookings', 5], booking(mode)], [['bookings', 5, 'live'], live(mode)]],
  '/f/bookings/5',
)

describe('farmer live view', () => {
  it('per bigha: no taka estimate, shows the season plan', () => {
    const html = renderLive('per_bigha')
    expect(html).toContain(t('season.plan_label'))
    expect(html).not.toContain(t('live.estimate'))
  })

  it('hourly: keeps the estimate', () => {
    const html = renderLive('hourly')
    expect(html).toContain(t('live.estimate'))
    expect(html).not.toContain(t('season.plan_label'))
  })
})
