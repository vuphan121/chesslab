const OCR_ENDPOINT = 'https://helpman.komtera.lt/predict'

export async function recognizeBoardImage(file: Blob): Promise<string> {
  const form = new FormData()
  form.append('file', file, (file as File).name || 'screenshot.png')
  const response = await fetch(OCR_ENDPOINT, { method: 'POST', body: form })
  if (!response.ok) throw new Error(`Recognition failed (${response.status}).`)
  const payload = await response.json()
  const fen = payload?.results?.[0]?.fen
  if (typeof fen !== 'string' || !fen) throw new Error('No board found in that image.')
  const placement = fen.split(' ')[0]
  if (placement.split('/').length !== 8) throw new Error('The recognizer returned an invalid board.')
  return placement
}
