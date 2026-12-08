import type { SavedPositionSummary } from './types'

export const MAX_TAG_LENGTH = 40

export interface TagCount {
  name: string
  count: number
}

export function cleanTag(raw: string): string {
  return raw.replace(/\s+/g, ' ').trim().slice(0, MAX_TAG_LENGTH).trim()
}

export function tagCounts(positions: SavedPositionSummary[]): TagCount[] {
  const byKey = new Map<string, TagCount>()
  for (const position of positions) {
    for (const name of position.tags) {
      const key = name.toLowerCase()
      const known = byKey.get(key)
      if (known) known.count++
      else byKey.set(key, { name, count: 1 })
    }
  }
  return [...byKey.values()].sort((a, b) => b.count - a.count || a.name.localeCompare(b.name))
}

export function matchingTags(all: TagCount[], selected: string[], query: string): TagCount[] {
  const needle = cleanTag(query).toLowerCase()
  const taken = new Set(selected.map((t) => t.toLowerCase()))
  const matches = all.filter((t) => !taken.has(t.name.toLowerCase()) && t.name.toLowerCase().includes(needle))
  return matches.sort((a, b) => Number(b.name.toLowerCase().startsWith(needle)) - Number(a.name.toLowerCase().startsWith(needle)))
}

export function addTag(selected: string[], all: TagCount[], raw: string): string[] {
  const name = cleanTag(raw)
  const key = name.toLowerCase()
  if (!name || selected.some((t) => t.toLowerCase() === key)) return selected
  return [...selected, all.find((t) => t.name.toLowerCase() === key)?.name ?? name]
}

export function withAllTags(positions: SavedPositionSummary[], selected: string[]): SavedPositionSummary[] {
  const wanted = selected.map((t) => t.toLowerCase())
  return positions.filter((p) => {
    const has = new Set(p.tags.map((t) => t.toLowerCase()))
    return wanted.every((t) => has.has(t))
  })
}
