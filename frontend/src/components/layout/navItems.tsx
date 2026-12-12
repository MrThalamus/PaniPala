import type { ReactNode } from 'react'

export interface NavItem {
  to: string
  labelKey: string
  icon: ReactNode
}

const svg = (d: string) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" className="h-6 w-6" aria-hidden="true">
    <path d={d} />
  </svg>
)

const icons = {
  home: svg('M3 11l9-8 9 8M5 10v10h14V10'),
  book: svg('M4 5h16v15H4zM4 9h16M9 3v4M15 3v4'),
  bills: svg('M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6'),
  ledger: svg('M4 4h12a4 4 0 014 4v12H8a4 4 0 01-4-4zM8 9h8M8 13h6'),
  more: svg('M5 12h.01M12 12h.01M19 12h.01'),
  notifications: svg('M6 16V11a6 6 0 1112 0v5l2 2H4zM10 21h4'),
  settings: svg('M12 15a3 3 0 100-6 3 3 0 000 6zM19 12h2M3 12h2M12 3v2M12 19v2'),
}

// Phase 0 placeholder: farmer-style items. Role-specific menus come in Phase 3.
export const bottomNavItems: NavItem[] = [
  { to: '/', labelKey: 'nav.home', icon: icons.home },
  { to: '/book', labelKey: 'nav.book', icon: icons.book },
  { to: '/bills', labelKey: 'nav.bills', icon: icons.bills },
  { to: '/ledger', labelKey: 'nav.ledger', icon: icons.ledger },
  { to: '/more', labelKey: 'nav.more', icon: icons.more },
]

export const sidebarItems: NavItem[] = [
  ...bottomNavItems.filter((i) => i.to !== '/more'),
  { to: '/notifications', labelKey: 'nav.notifications', icon: icons.notifications },
  { to: '/settings', labelKey: 'nav.settings', icon: icons.settings },
]
