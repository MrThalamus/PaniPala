import { describe, expect, it } from 'vitest'
import bn from '../i18n/bn.json'
import en from '../i18n/en.json'

type Tree = Record<string, unknown>

function keys(obj: Tree, prefix = ''): string[] {
  return Object.entries(obj).flatMap(([k, v]) =>
    v && typeof v === 'object' ? keys(v as Tree, `${prefix}${k}.`) : [`${prefix}${k}`],
  )
}

function has(tree: Tree, key: string): boolean {
  let node: unknown = tree
  for (const part of key.split('.')) {
    if (!node || typeof node !== 'object' || !(part in (node as Tree))) return false
    node = (node as Tree)[part]
  }
  return typeof node === 'string'
}

// Every component/page source, read as text at test time (Vite glob, no Node fs types needed).
const sources = import.meta.glob(['../**/*.tsx', '../**/*.ts', '!../test/**'], {
  query: '?raw', import: 'default', eager: true,
}) as Record<string, string>

/** Literal keys passed to t('…'), t("…") and labelKey: '…' in the sources. */
function usedKeys(): Map<string, string> {
  const found = new Map<string, string>()
  const patterns = [/\bt\(\s*'([a-z_]+(?:\.[a-zA-Z0-9_]+)+)'/g, /\bt\(\s*"([a-z_]+(?:\.[a-zA-Z0-9_]+)+)"/g,
                    /labelKey:\s*'([a-z_]+(?:\.[a-zA-Z0-9_]+)+)'/g]
  for (const [file, text] of Object.entries(sources)) {
    for (const re of patterns) {
      for (const m of text.matchAll(re)) found.set(m[1], file)
    }
  }
  return found
}

/** Values in bn.json that are not translated (identical to English and contain Latin words). */
const ALLOWED_LATIN = /^(PaniPala|SMS|bKash|bKash TrxID|Applink.*|Django.*|.*\{\{.*\}\}.*)$/

describe('i18n', () => {
  it('bn.json and en.json have identical key sets', () => {
    expect(keys(bn).sort()).toEqual(keys(en).sort())
  })

  it('every literal key used in the code exists in both languages', () => {
    const missing = [...usedKeys()].filter(([k]) => !has(bn, k) || !has(en, k)).map(([k, f]) => `${k} (${f})`)
    expect(missing).toEqual([])
  })

  it('no empty translations', () => {
    const empty = [...keys(bn).filter((k) => !String(lookup(bn, k)).trim()), ...keys(en).filter((k) => !String(lookup(en, k)).trim())]
    expect(empty).toEqual([])
  })

  it('Bangla strings are actually Bangla (except brand names and codes)', () => {
    const untranslated = keys(bn).filter((k) => {
      const v = String(lookup(bn, k))
      return v === String(lookup(en, k)) && /[A-Za-z]{3,}/.test(v) && !ALLOWED_LATIN.test(v)
    })
    expect(untranslated).toEqual([])
  })

  it('placeholders match between languages', () => {
    const vars = (s: string) => [...s.matchAll(/\{\{(\w+)\}\}/g)].map((m) => m[1]).sort()
    const mismatched = keys(bn).filter((k) => vars(String(lookup(bn, k))).join() !== vars(String(lookup(en, k))).join())
    expect(mismatched).toEqual([])
  })
})

function lookup(tree: Tree, key: string): unknown {
  return key.split('.').reduce<unknown>((node, part) => (node as Tree)?.[part], tree)
}
