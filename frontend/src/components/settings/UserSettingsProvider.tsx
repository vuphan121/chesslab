'use client'

import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import {
  getUserSettings,
  saveUserSettings,
  type BoardTheme,
  type PieceTheme,
  type UserSettings,
} from '@/lib/api/client'
import { applyBoardTheme } from '@/lib/boardThemes'

interface UserSettingsContextValue {
  settings: UserSettings
  savePieceTheme: (pieceTheme: PieceTheme) => Promise<void>
  saveBoardTheme: (boardTheme: BoardTheme) => Promise<void>
}

const DEFAULT_SETTINGS: UserSettings = { pieceTheme: 'classic' }
const UserSettingsContext = createContext<UserSettingsContextValue | null>(null)

export default function UserSettingsProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = useState(DEFAULT_SETTINGS)

  useEffect(() => {
    let active = true
    getUserSettings({
      onUpdate: (updated) => {
        if (active) setSettings(updated)
      },
    })
      .then((loaded) => {
        if (active) setSettings(loaded)
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    applyBoardTheme(settings.boardTheme, document.documentElement)
  }, [settings.boardTheme])

  const value = useMemo<UserSettingsContextValue>(() => {
    const save = async (next: UserSettings) => {
      const previous = settings
      setSettings(next)
      try {
        setSettings(await saveUserSettings(next))
      } catch (error) {
        setSettings(previous)
        throw error
      }
    }
    return {
      settings,
      savePieceTheme: (pieceTheme) => save({ ...settings, pieceTheme }),
      saveBoardTheme: (boardTheme) => save({ ...settings, boardTheme }),
    }
  }, [settings])

  return <UserSettingsContext.Provider value={value}>{children}</UserSettingsContext.Provider>
}

export function useUserSettings(): UserSettingsContextValue {
  const context = useContext(UserSettingsContext)
  if (!context) throw new Error('useUserSettings must be used within UserSettingsProvider')
  return context
}

export function pieceImagePath(theme: PieceTheme, filename: string): string {
  return theme === 'glass' ? `/pieces/glass/${filename}` : `/pieces/${filename}`
}
