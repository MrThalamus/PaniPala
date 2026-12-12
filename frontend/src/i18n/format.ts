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

/** Today's date in Dhaka as YYYY-MM-DD. */
export function todayDhaka(): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: TZ }).format(new Date())
}
