import { copyFileSync, existsSync, mkdirSync, statSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const from = join(root, 'node_modules', 'stockfish', 'bin')
const to = join(root, 'public', 'stockfish')
const files = ['stockfish-19-single.js', 'stockfish-19-single.wasm']

if (!existsSync(from)) {
  console.warn('copy-stockfish: node_modules/stockfish not found, the app will use the lite engine only')
  process.exit(0)
}
mkdirSync(to, { recursive: true })
for (const f of files) {
  const src = join(from, f)
  const dst = join(to, f)
  if (!existsSync(src)) {
    console.warn(`copy-stockfish: ${f} missing from the stockfish package`)
    continue
  }
  if (existsSync(dst) && statSync(dst).size === statSync(src).size) continue
  copyFileSync(src, dst)
  console.log(`copy-stockfish: copied ${f}`)
}
