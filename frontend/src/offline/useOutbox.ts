import { useEffect, useState } from 'react'
import type { OutboxItem } from './db.ts'
import { listOutbox, OUTBOX_EVENT } from './outbox.ts'

/** Current outbox items + online state; re-reads on every outbox change and on online/offline. */
export function useOutbox() {
  const [items, setItems] = useState<OutboxItem[]>([])
  const [online, setOnline] = useState(() => (typeof navigator === 'undefined' ? true : navigator.onLine))
  useEffect(() => {
    let alive = true
    const load = () => { listOutbox().then((x) => alive && setItems(x)).catch(() => undefined) }
    const onOnline = () => setOnline(true)
    const onOffline = () => setOnline(false)
    load()
    window.addEventListener(OUTBOX_EVENT, load)
    window.addEventListener('online', onOnline)
    window.addEventListener('offline', onOffline)
    return () => {
      alive = false
      window.removeEventListener(OUTBOX_EVENT, load)
      window.removeEventListener('online', onOnline)
      window.removeEventListener('offline', onOffline)
    }
  }, [])
  return {
    online,
    items,
    queued: items.filter((i) => i.status === 'queued'),
    failed: items.filter((i) => i.status === 'failed'),
  }
}
