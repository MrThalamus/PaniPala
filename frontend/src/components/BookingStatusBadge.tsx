import { useTranslation } from 'react-i18next'
import type { BookingStatus } from '../api/types.ts'
import Badge, { type BadgeTone } from './ui/Badge.tsx'

const TONE: Record<BookingStatus, BadgeTone> = {
  requested: 'amber',
  confirmed: 'green',
  running: 'blue',
  paused: 'orange',
  completed: 'slate',
  cancelled: 'slate',
  removed: 'red',
  no_show: 'red',
}

export default function BookingStatusBadge({ status }: { status: BookingStatus }) {
  const { t } = useTranslation()
  return <Badge tone={TONE[status]}>{t(`status.booking.${status}`)}</Badge>
}
