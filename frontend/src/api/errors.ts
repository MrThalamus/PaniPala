import type { TFunction } from 'i18next'
import { ApiError } from './client.ts'

/** User-facing text for any error: `error.<code>` with the error's fields as params. */
export function errorMessage(t: TFunction, err: unknown): string {
  if (err instanceof ApiError) {
    return t(`error.${err.code}`, { ...err.fields, defaultValue: t('error.generic') })
  }
  return t('error.generic')
}

/** Per-field messages of a `validation_error` (codes -> `field_error.<code>`). */
export function fieldErrors(t: TFunction, err: unknown): Record<string, string> {
  if (!(err instanceof ApiError) || err.code !== 'validation_error') return {}
  const out: Record<string, string> = {}
  for (const [field, codes] of Object.entries(err.fields)) {
    const code = Array.isArray(codes) ? String(codes[0]) : String(codes)
    out[field] = t(`field_error.${code}`, { defaultValue: t('field_error.invalid') })
  }
  return out
}
