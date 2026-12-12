// Phone helpers mirroring backend core/phone.py. Stored form: 8801XXXXXXXXX.

const BANGLA_DIGITS = '০১২৩৪৫৬৭৮৯'

export function asciiDigits(s: string): string {
  return s.replace(/[০-৯]/g, (d) => String(BANGLA_DIGITS.indexOf(d)))
}

export function normalizePhone(raw: string): string | null {
  let s = asciiDigits(raw).replace(/[\s\-()]/g, '').trim()
  if (s.toLowerCase().startsWith('tel:')) s = s.slice(4)
  if (s.startsWith('+')) s = s.slice(1)
  if (s.startsWith('01') && s.length === 11) s = `88${s}`
  return /^8801[3-9]\d{8}$/.test(s) ? s : null
}

export function isBanglalink(phone880: string): boolean {
  return ['19', '14'].includes(phone880.slice(3, 5))
}

/** 8801912345678 -> 01912345678 */
export function localPhone(phone880: string): string {
  return phone880.startsWith('880') ? `0${phone880.slice(3)}` : phone880
}
