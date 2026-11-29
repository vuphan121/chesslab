'use client'

import type { ReactNode } from 'react'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import PageSwitcher from './PageSwitcher'
import { clearToken } from '@/lib/auth/token'

interface Props {
  leftExtra?: ReactNode
  right?: ReactNode
}

function SettingsLink() {
  const pathname = usePathname()
  const active = pathname === '/settings' || pathname === '/statistics'
  return (
    <Link
      href="/settings"
      title="Settings"
      aria-label="Settings"
      aria-current={active ? 'page' : undefined}
      className="tap"
      style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', width: 30, height: 30, borderRadius: 8, color: active ? '#2f6db0' : '#a3a099', background: active ? '#f2f8fd' : 'transparent' }}
    >
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <circle cx="12" cy="12" r="3" />
        <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
      </svg>
    </Link>
  )
}

export default function TopBar({ leftExtra, right }: Props) {
  return (
    <div
      className="topbar"
      style={{
        display: 'flex',
        alignItems: 'center',
        flexWrap: 'wrap',
        width: '100%',
        background: '#fff',
        boxShadow: '0 1px 0 rgba(28,27,24,0.07), 0 4px 16px rgba(28,27,24,0.03)',
        boxSizing: 'border-box',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', padding: '2px 0' }}>
        <span style={{ fontWeight: 600, fontSize: 17, letterSpacing: '-0.3px' }}>
          Chess<span style={{ color: '#2f6db0' }}>lab</span>
        </span>
      </div>

      {leftExtra}

      <PageSwitcher />

      <div className="gap-2 sm:gap-[9px]" style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', flexWrap: 'wrap' }}>
        {right}
        <SettingsLink />
        <button
          onClick={() => clearToken()}
          title="Sign out"
          style={{
            fontSize: 12,
            fontWeight: 600,
            color: '#a3a099',
            background: 'transparent',
            border: 'none',
            padding: '6px 4px',
            cursor: 'pointer',
          }}
        >
          Sign out
        </button>
      </div>
    </div>
  )
}
