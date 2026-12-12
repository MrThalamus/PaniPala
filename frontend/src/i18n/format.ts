// Locale-aware formatting. Bangla mode uses Bangla numerals. Times are shown in Asia/Dhaka.

const TZ = 'Asia/Dhaka'

const locale = (lang: string) => (lang === 'bn' ? 'bn-BD' : 'en-BD')

export function num(n: number, lang: string): string {
  return new Intl.NumberFormat(locale(lang)).format(n)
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
