export function chapterTitle(chapter: { number: number; name: string; label?: string }): string {
  const label = chapter.label ?? String(chapter.number)
  return label ? `${label}. ${chapter.name}` : chapter.name
}
