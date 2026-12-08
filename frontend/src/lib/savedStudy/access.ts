'use client'

import { useSyncExternalStore } from 'react'
import { usernameFromToken } from '@/lib/activity/tracker'
import { getToken, onAuthChange } from '@/lib/auth/token'

const SAVED_STUDY_ACCOUNT = 'vuphan121'

export function canUseSavedStudy(token: string | null): boolean {
  return token !== null && usernameFromToken(token) === SAVED_STUDY_ACCOUNT
}

export function useSavedStudyAccess(): boolean {
  return useSyncExternalStore(
    onAuthChange,
    () => canUseSavedStudy(getToken()),
    () => false,
  )
}
