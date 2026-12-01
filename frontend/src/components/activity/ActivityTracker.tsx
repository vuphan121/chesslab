'use client'

import { useEffect } from 'react'
import { sendActivity } from '@/lib/api/client'
import { getToken } from '@/lib/auth/token'
import { flushActivity, markActive, usernameFromToken, type ActivityDeps } from '@/lib/activity/tracker'

const TICK_MS = 30 * 1000

function newId(): string {
  return crypto.randomUUID?.() ?? `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`
}

function currentUser(): string | null {
  const token = getToken()
  return token ? usernameFromToken(token) : null
}

export default function ActivityTracker() {
  useEffect(() => {
    const deps: ActivityDeps = { storage: window.localStorage, now: () => Date.now(), newId }
    let sending = false
    const flush = () => {
      const username = currentUser()
      if (!username || sending || !navigator.onLine) return
      sending = true
      void flushActivity(deps, username, async (events) => (currentUser() === username ? sendActivity(events) : 'retry'))
        .finally(() => { sending = false })
    }
    const tick = () => {
      const username = currentUser()
      if (username && document.visibilityState === 'visible') markActive(deps, username)
      flush()
    }
    tick()
    const timer = window.setInterval(tick, TICK_MS)
    document.addEventListener('visibilitychange', tick)
    window.addEventListener('online', flush)
    return () => {
      window.clearInterval(timer)
      document.removeEventListener('visibilitychange', tick)
      window.removeEventListener('online', flush)
    }
  }, [])
  return null
}
