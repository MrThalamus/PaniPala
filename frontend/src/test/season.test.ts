import { describe, expect, it } from 'vitest'
import cases from '../../../shared/season_cases.json'
import { installmentAmount, installmentDueDates, seasonTotal, splitInstallments } from '../lib/billing.ts'

// Same vectors as backend/apps/billing/tests/test_season_engine.py (docs/BIGHA_MODE.md 4.1).

describe('season totals and split', () => {
  it('has the required cases', () => {
    const names = Object.values(cases).flat().map((c) => c.name)
    for (const n of ['three_bigha', 'two_bigha', 'odd_area', 'remainder_last', 'half_up_rounds_up',
      'half_up_rounds_down', 'small_plot', 'adjust_first', 'adjust_last', 'due_dates']) {
      expect(names).toContain(n)
    }
  })

  it.each(cases.totals.map((c) => [c.name, c] as const))('%s', (_n, c) => {
    const total = seasonTotal(c.area_decimal, c.bigha_rate)
    expect(total).toBe(c.expect.total)
    expect(splitInstallments(total, c.installments)).toEqual(c.expect.split)
  })
})

describe('area adjustments (R17)', () => {
  it.each(cases.adjustments.map((c) => [c.name, c] as const))('%s', (_n, c) => {
    const total = seasonTotal(c.claimed_area_decimal, c.bigha_rate)
    expect(total).toBe(c.expect.new_total)
    expect(installmentAmount(total, c.installments, c.installment_no, c.earlier_amounts)).toBe(c.expect.amount)
    const then = (c.expect as { then?: { installment_no: number; earlier_amounts: number[]; amount: number } }).then
    if (then) expect(installmentAmount(total, c.installments, then.installment_no, then.earlier_amounts)).toBe(then.amount)
  })

  it('never gives a negative last installment', () => {
    expect(installmentAmount(100, 2, 2, [250])).toBe(0)
  })
})

describe('due dates (R16)', () => {
  it.each(cases.due_dates.map((c) => [c.name, c] as const))('%s', (_n, c) => {
    expect(installmentDueDates(c.season_start, c.season_end, c.installments)).toEqual(c.expect)
  })
})

describe('invalid input', () => {
  it.each([
    ['zero area', () => seasonTotal(0, 1500)],
    ['zero rate', () => seasonTotal(99, 0)],
    ['0 installments', () => splitInstallments(100, 0)],
    ['4 installments', () => splitInstallments(100, 4)],
    ['installment out of range', () => installmentAmount(100, 2, 3, [])],
    ['season backwards', () => installmentDueDates('2027-02-01', '2027-01-01', 2)],
  ])('%s throws', (_n, fn) => {
    expect(fn).toThrow()
  })
})
