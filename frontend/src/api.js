async function request(path, options = {}) {
  const response = await fetch(`/api${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json' },
  })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(
      typeof body?.detail === 'string'
        ? body.detail
        : `Request failed (${response.status}). Is the backend running?`,
    )
  }
  return response
}

const json = async (path, options) => (await request(path, options)).json()

export const listProviders = () => json('/providers')
export const getUsage = () => json('/usage')
export const listConversations = () => json('/conversations')
export const getConversation = (id) => json(`/conversations/${id}`)
export const createConversation = () => json('/conversations', { method: 'POST' })
export const deleteConversation = (id) => request(`/conversations/${id}`, { method: 'DELETE' })

/** Ask the council. `onTurn` receives the whole turn after every change. */
export async function ask(id, body, onTurn, signal) {
  const response = await request(`/conversations/${id}/ask`, {
    method: 'POST',
    body: JSON.stringify(body),
    signal,
  })
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  // One event can span several network chunks, so keep the unfinished part
  let buffer = ''
  for (;;) {
    const { done, value } = await reader.read()
    if (done) return
    buffer += value
    const events = buffer.split('\n\n')
    buffer = events.pop()
    for (const event of events) onTurn(JSON.parse(event.slice('data: '.length)))
  }
}
