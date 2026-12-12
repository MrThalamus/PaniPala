// Locale-aware formatting. Bangla mode uses Bangla numerals. Times are shown in Asia/Dhaka.

const TZ = 'Asia/Dhaka'
const BN_DIGITS = '০১২৩৪৫৬৭৮৯'

const locale = (lang: string) => (lang === 'bn' ? 'bn-BD' : 'en-BD')

export function num(n: number, lang: string): string {
  return new Intl.NumberFormat(locale(lang)).format(n)
}

/** Replace ASCII digits with Bangla digits in bn mode ("06:00" -> "০৬:০০"). */
export function digits(s: string, lang: string): string {
  return lang === 'bn' ? s.replace(/\d/g, (d) => BN_DIGITS[Number(d)]) : s
}

export function taka(n: number, lang: string): string {
  return `৳${num(n, lang)}`
}

export function timeRange(start: string, end: string, lang: string): string {
  return digits(`${start}–${end}`, lang)
}

export function dateTime(iso: string, lang: string): string {
  return new Intl.DateTimeFormat(locale(lang), {
    timeZone: TZ,
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hourCycle: 'h23',
  }).format(new Date(iso))
}

/** "2027-02-06" -> "৬ ফেব্রুয়ারি ২০২৭" / "6 Feb 2027" */
export function date(isoDate: string, lang: string): string {
  return new Intl.DateTimeFormat(locale(lang), { timeZone: 'UTC', day: 'numeric', month: 'short', year: 'numeric' })
    .format(new Date(`${isoDate}T00:00:00Z`))
}

/** Time of day (HH:MM, 24 h, Dhaka) of an ISO datetime. */
export function timeOf(iso: string, lang: string): string {
  const s = new Intl.DateTimeFormat('en-GB', { timeZone: TZ, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })
    .format(new Date(iso))
  return digits(s, lang)
}

/** Short weekday + day + month for a YYYY-MM-DD date. */
export function dayParts(isoDate: string, lang: string): { weekday: string; day: string; month: string } {
  const d = new Date(`${isoDate}T00:00:00Z`)
  const fmt = (o: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat(locale(lang), { timeZone: 'UTC', ...o }).format(d)
  return { weekday: fmt({ weekday: 'short' }), day: fmt({ day: 'numeric' }), month: fmt({ month: 'short' }) }
}

/** YYYY-MM-DD plus `days`. */
export function addDays(isoDate: string, days: number): string {
  const d = new Date(`${isoDate}T00:00:00Z`)
  d.setUTCDate(d.getUTCDate() + days)
  return d.toISOString().slice(0, 10)
}

/** Today's date in Dhaka as YYYY-MM-DD. */
export function todayDhaka(): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: TZ }).format(new Date())
}
