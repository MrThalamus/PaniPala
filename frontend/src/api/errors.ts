import type { TFunction } from 'i18next'
import { ApiError } from './client.ts'

/** User-facing text for any error: `error.<code>` with the error's fields as params. */
export function errorMessage(t: TFunction, err: unknown): string {
  if (err instanceof ApiError) {
    return t(`error.${err.code}`, { ...err.fields, defaultValue: t('error.generic') })
  }
  return t('error.generic')
}
