import { describe, expect, it } from 'vitest'
import bn from '../i18n/bn.json'
import en from '../i18n/en.json'

function keys(obj: Record<string, unknown>, prefix = ''): string[] {
  return Object.entries(obj).flatMap(([k, v]) =>
    v && typeof v === 'object' ? keys(v as Record<string, unknown>, `${prefix}${k}.`) : [`${prefix}${k}`],
  )
}

describe('i18n', () => {
  it('bn.json and en.json have identical key sets', () => {
    expect(keys(bn).sort()).toEqual(keys(en).sort())
  })
})
