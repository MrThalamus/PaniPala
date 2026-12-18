import type { ReactNode } from 'react'
import type { Role } from '../../api/types.ts'

export interface NavItem {
  to: string
  labelKey: string
  icon: ReactNode
  end?: boolean
}

export interface NavConfig {
  bottom: NavItem[] // shown in the mobile bottom nav (max 4 + "More", or 5 without)
  more: NavItem[] // "More" sheet on mobile; listed after `bottom` in the sidebar
}

const svg = (d: string) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round"
       strokeLinejoin="round" className="h-6 w-6 shrink-0" aria-hidden="true">
    <path d={d} />
  </svg>
)

export const icons = {
  home: svg('M3 11l9-8 9 8M5 10v10h14V10'),
  book: svg('M4 5h16v15H4zM4 9h16M9 3v4M15 3v4M8 13h3v3H8z'),
  bills: svg('M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6'),
  ledger: svg('M4 4h12a4 4 0 014 4v12H8a4 4 0 01-4-4zM8 9h8M8 13h6'),
  more: svg('M5 12h.01M12 12h.01M19 12h.01'),
  bell: svg('M6 16v-5a6 6 0 1112 0v5l2 2H4zM10 21h4'),
  settings: svg('M12 15a3 3 0 100-6 3 3 0 000 6zM19.4 15a1.7 1.7 0 00.3 1.8l.1.1a2 2 0 11-2.8 2.8l-.1-.1a1.7 1.7 0 00-1.8-.3 1.7 1.7 0 00-1 1.5V21a2 2 0 11-4 0v-.1a1.7 1.7 0 00-1.1-1.5 1.7 1.7 0 00-1.8.3l-.1.1a2 2 0 11-2.8-2.8l.1-.1a1.7 1.7 0 00.3-1.8 1.7 1.7 0 00-1.5-1H3a2 2 0 110-4h.1a1.7 1.7 0 001.5-1.1 1.7 1.7 0 00-.3-1.8l-.1-.1a2 2 0 112.8-2.8l.1.1a1.7 1.7 0 001.8.3H9a1.7 1.7 0 001-1.5V3a2 2 0 114 0v.1a1.7 1.7 0 001 1.5 1.7 1.7 0 001.8-.3l.1-.1a2 2 0 112.8 2.8l-.1.1a1.7 1.7 0 00-.3 1.8V9a1.7 1.7 0 001.5 1H21a2 2 0 110 4h-.1a1.7 1.7 0 00-1.5 1z'),
  plots: svg('M3 7l6-3 6 3 6-3v13l-6 3-6-3-6 3zM9 4v13M15 7v13'),
  list: svg('M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01'),
  today: svg('M12 7v5l3 2M21 12a9 9 0 11-18 0 9 9 0 0118 0z'),
  inbox: svg('M22 12h-6l-2 3h-4l-2-3H2M5.5 5h13L22 12v6a2 2 0 01-2 2H4a2 2 0 01-2-2v-6z'),
  dues: svg('M3 7h18v12H3zM3 7l3-3h12l3 3M16 13h2'),
  payments: svg('M2 7h20v10H2zM12 15a3 3 0 100-6 3 3 0 000 6zM6 12h.01M18 12h.01'),
  pump: svg('M12 3s6 6.5 6 11a6 6 0 11-12 0c0-4.5 6-11 6-11z'),
  subscription: svg('M12 2l3 6 6 .9-4.5 4.3 1 6.3L12 16.5 6.5 19.5l1-6.3L3 8.9 9 8z'),
  dashboard: svg('M3 3h8v8H3zM13 3h8v5h-8zM13 10h8v11h-8zM3 13h8v8H3z'),
  users: svg('M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2M9 11a4 4 0 100-8 4 4 0 000 8zM23 21v-2a4 4 0 00-3-3.9M16 3.1a4 4 0 010 7.8'),
  sms: svg('M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z'),
  audit: svg('M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'),
  season: svg('M12 21V11M12 11c0-4 3-7 7-7 0 4-3 7-7 7zM12 14c0-3-2.5-5.5-6-5.5 0 3 2.5 5.5 6 5.5zM5 21h14'),
}

const notifications: NavItem = { to: '/notifications', labelKey: 'nav.notifications', icon: icons.bell }
const settings: NavItem = { to: '/settings', labelKey: 'nav.settings', icon: icons.settings }

const NAV: Record<Role, NavConfig> = {
  farmer: {
    bottom: [
      { to: '/f', labelKey: 'nav.home', icon: icons.home, end: true },
      { to: '/f/book', labelKey: 'nav.book', icon: icons.book },
      { to: '/f/bills', labelKey: 'nav.bills', icon: icons.bills },
      { to: '/f/ledger', labelKey: 'nav.ledger', icon: icons.ledger },
    ],
    more: [
      { to: '/f/plots', labelKey: 'nav.plots', icon: icons.plots },
      { to: '/f/bookings', labelKey: 'nav.bookings', icon: icons.list },
      { to: '/f/season', labelKey: 'nav.season', icon: icons.season },
      notifications,
      settings,
    ],
  },
  owner: {
    bottom: [
      { to: '/o', labelKey: 'nav.home', icon: icons.home, end: true },
      { to: '/o/today', labelKey: 'nav.today', icon: icons.today },
      { to: '/o/inbox', labelKey: 'nav.inbox', icon: icons.inbox },
      { to: '/o/dues', labelKey: 'nav.dues', icon: icons.dues },
    ],
    more: [
      { to: '/o/bills', labelKey: 'nav.bills', icon: icons.bills },
      { to: '/o/payments', labelKey: 'nav.payments', icon: icons.payments },
      { to: '/o/season', labelKey: 'nav.season', icon: icons.season },
      { to: '/o/pumps/new', labelKey: 'nav.pump', icon: icons.pump },
      { to: '/o/subscription', labelKey: 'nav.subscription', icon: icons.subscription },
      notifications,
      settings,
    ],
  },
  admin: {
    bottom: [
      { to: '/admin', labelKey: 'nav.dashboard', icon: icons.dashboard, end: true },
      { to: '/admin/users', labelKey: 'nav.users', icon: icons.users },
      { to: '/admin/pumps', labelKey: 'nav.pumps', icon: icons.pump },
      { to: '/admin/sms', labelKey: 'nav.sms', icon: icons.sms },
      { to: '/admin/audit', labelKey: 'nav.audit', icon: icons.audit },
    ],
    more: [settings], // sidebar only; on mobile Settings is the gear in the top bar
  },
}

export function navFor(role: Role): NavConfig {
  return NAV[role]
}

/** Bottom nav shows a "More" button only when it fits (max 5 items). */
export function hasMoreButton(nav: NavConfig): boolean {
  return nav.more.length > 0 && nav.bottom.length < 5
}
