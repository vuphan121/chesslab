'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'

const TABS = [
  { href: '/settings', label: 'General' },
  { href: '/statistics', label: 'Statistics' },
]

export default function SettingsTabs() {
  const pathname = usePathname()
  return (
    <nav aria-label="Settings sections" style={{ display: 'flex', justifyContent: 'center', marginTop: 20 }}>
      <div style={{ display: 'flex', gap: 4, padding: 4, background: '#fff', borderRadius: 999, boxShadow: '0 1px 3px rgba(0,0,0,0.06), inset 0 0 0 1px rgba(0,0,0,0.05)' }}>
        {TABS.map((tab) => {
          const active = pathname === tab.href
          return (
            <Link
              key={tab.href}
              href={tab.href}
              aria-current={active ? 'page' : undefined}
              className="tap"
              style={{ fontSize: 13, fontWeight: 600, padding: '6px 18px', borderRadius: 999, textDecoration: 'none', background: active ? '#4a90d9' : 'transparent', color: active ? '#fff' : '#6a675f' }}
            >
              {tab.label}
            </Link>
          )
        })}
      </div>
    </nav>
  )
}
