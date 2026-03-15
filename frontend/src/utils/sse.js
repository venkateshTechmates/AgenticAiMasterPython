/**
 * Parse a fetch() ReadableStream as Server-Sent Events.
 * Handles multi-line data, named events, and partial chunks.
 *
 * @param {ReadableStream} body  — response.body from fetch()
 * @param {(event: string, data: any) => void} onEvent  — called per SSE event
 */
export async function parseSSEStream(body, onEvent) {
  const reader = body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break

    buffer += decoder.decode(value, { stream: true })
    // Normalise CRLF → LF so blank-line detection works regardless of server OS
    const lines = buffer.replace(/\r\n/g, '\n').replace(/\r/g, '\n').split('\n')
    buffer = lines.pop() ?? '' // keep incomplete last line

    let eventName = 'message'
    let dataLines = []

    for (const line of lines) {
      if (line.startsWith('event:')) {
        eventName = line.slice(6).trim()
      } else if (line.startsWith('data:')) {
        dataLines.push(line.slice(5).trim())
      } else if (line.trim() === '') {
        // blank line = dispatch event
        if (dataLines.length) {
          const raw = dataLines.join('\n')
          let parsed
          try {
            parsed = JSON.parse(raw)
          } catch {
            parsed = raw
          }
          onEvent(eventName, parsed)
        }
        // reset for next event
        eventName = 'message'
        dataLines = []
      }
    }
  }
}
