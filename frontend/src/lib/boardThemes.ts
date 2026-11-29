import type { BoardTheme } from '@/lib/api/client'

export interface BoardThemeStyle {
  id: BoardTheme
  name: string
  texture: string
  highlight: string
  labelOnDark: string
  labelOnLight: string
}

export const BOARD_THEMES: BoardThemeStyle[] = [
  { id: 'icy-sea', name: 'Icy Sea', texture: '/board-texture.png', highlight: '#7ecae8', labelOnDark: 'rgba(176, 196, 216, 0.9)', labelOnLight: 'rgba(100, 140, 170, 0.9)' },
  { id: 'wood', name: 'Wood', texture: '/boards/wood.webp', highlight: '#d9c454', labelOnDark: 'rgba(240, 217, 171, 0.95)', labelOnLight: 'rgba(122, 78, 42, 0.95)' },
  { id: 'orange', name: 'Orange wood', texture: '/boards/orange.webp', highlight: '#e9cf4f', labelOnDark: 'rgba(245, 213, 170, 0.95)', labelOnLight: 'rgba(163, 83, 37, 0.95)' },
  { id: 'blue', name: 'Blue', texture: '/boards/blue.svg', highlight: '#7ecae8', labelOnDark: 'rgba(234, 233, 210, 0.95)', labelOnLight: 'rgba(75, 115, 153, 0.95)' },
]

export function boardThemeStyle(id: BoardTheme | undefined): BoardThemeStyle {
  return BOARD_THEMES.find((theme) => theme.id === id) ?? BOARD_THEMES[0]
}

export function applyBoardTheme(id: BoardTheme | undefined, target: HTMLElement): void {
  const theme = boardThemeStyle(id)
  target.style.setProperty('--board-texture', `url('${theme.texture}')`)
  target.style.setProperty('--board-highlight', theme.highlight)
  target.style.setProperty('--board-label-on-dark', theme.labelOnDark)
  target.style.setProperty('--board-label-on-light', theme.labelOnLight)
}
