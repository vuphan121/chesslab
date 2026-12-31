import type { BookItem } from '@/lib/books/types'

const LONG_SURNAMES = ['Vallejo Pons', 'Salgado Lopez', 'Dominguez Perez', 'Yu Yangyi', 'Zhao Jun', 'Ni Hua', 'Liu Qingnan', 'Xiu Deshun', 'Bu Xiangzhi', 'Suri Vaibhav', 'Tan Zhongyi', 'Ju Wenjun', 'Hou Yifan', 'de Ruiter', 'de Verdier', 'DEEP FRITZ', 'Anton Guijarro', 'Fluvia Poyatos', 'Berg Hansen', 'Skytte Hagen']

function surname(name: string): string {
  const long = LONG_SURNAMES.find((known) => name.endsWith(known))
  if (long) return long
  const words = name.trim().split(/\s+/)
  return words[words.length - 1]
}

export function gameTitle(prompt: string): string {
  return prompt.split(' – ').map(surname).join(' – ')
}

export function exerciseNumber(item: BookItem): number | null {
  const match = /^Exercise (\d+)/.exec(item.prompt)
  return match ? Number(match[1]) : null
}
