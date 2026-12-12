import { useTranslation } from 'react-i18next'
import { num } from '../../i18n/format.ts'
import Button from './Button.tsx'

const PAGE_SIZE = 50

/** Previous / next for admin lists (page size 50). */
export default function Pager({ page, count, onPage }: { page: number; count: number; onPage: (p: number) => void }) {
  const { t, i18n } = useTranslation()
  const pages = Math.max(1, Math.ceil(count / PAGE_SIZE))
  if (pages <= 1) return null
  return (
    <nav className="flex items-center justify-between gap-2" aria-label={t('admin.pages')}>
      <Button variant="secondary" disabled={page <= 1} onClick={() => onPage(page - 1)}>← {t('admin.prev')}</Button>
      <span className="text-sm text-slate-600">{t('admin.page_of', { page: num(page, i18n.language), pages: num(pages, i18n.language) })}</span>
      <Button variant="secondary" disabled={page >= pages} onClick={() => onPage(page + 1)}>{t('admin.next')} →</Button>
    </nav>
  )
}
