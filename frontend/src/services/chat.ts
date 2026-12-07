
const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ??
  'http://127.0.0.1:8000/api/v1'

export interface ChatMessage {
  role: 'system' | 'user' | 'assistant'
  content: string
}

export interface ChatOptions {
  connectionId: string
  model?: string
  messages: ChatMessage[]
  temperature: number
  maxTokens: number
}

interface StreamEvent {
  type?: string
  delta?: string
  finish_reason?: string | null
  usage?: {
    prompt_tokens?: number | null
    completion_tokens?: number | null
    total_tokens?: number | null
  } | null
  error?: string
}

async function getErrorMessage(response: Response): Promise<string> {
  try {
    const body = await response.json()

    if (Array.isArray(body.detail)) {
      return body.detail
        .map((item: { loc?: unknown[]; msg?: string }) => {
          const location = item.loc?.join('.') ?? 'request'
          return `${location}: ${item.msg ?? 'Invalid value'}`
        })
        .join('\n')
    }

    return body.detail ?? body.message ?? `HTTP ${response.status}`
  } catch {
    return `HTTP ${response.status}: ${response.statusText}`
  }
}

function processEvent(
  rawEvent: string,
  onToken: (token: string) => void,
): boolean {
  const lines = rawEvent.split(/\r?\n/)

  const eventName = lines
    .find((line) => line.startsWith('event:'))
    ?.slice(6)
    .trim()

  const data = lines
    .filter((line) => line.startsWith('data:'))
    .map((line) => line.slice(5).trim())
    .join('\n')

  if (!data || data === '[DONE]') {
    return false
  }

  let event: StreamEvent

  try {
    event = JSON.parse(data) as StreamEvent
  } catch {
    throw new Error('Invalid SSE event received from backend.')
  }

  if (eventName === 'error' || event.type === 'error' || event.error) {
    throw new Error(event.error || 'Provider generation failed.')
  }

  if (event.type === 'delta' && typeof event.delta === 'string') {
    onToken(event.delta)
  }

  return event.type === 'done'
}

export async function streamChat(
  options: ChatOptions,
  onToken: (token: string) => void,
  signal?: AbortSignal,
): Promise<void> {
  if (!options.connectionId.trim()) {
    throw new Error('Select a provider connection first.')
  }

  const payload = {
    connection_id: options.connectionId,
    ...(options.model ? { model: options.model } : {}),
    messages: options.messages,
    temperature: options.temperature,
    max_tokens: options.maxTokens,
    stream: true,
  }

  const response = await fetch(`${API_BASE_URL}/chat/completions`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'text/event-stream',
    },
    body: JSON.stringify(payload),
    signal,
  })

  if (!response.ok) {
    throw new Error(await getErrorMessage(response))
  }

  if (!response.body) {
    throw new Error('Backend did not return a streaming response.')
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()

  let buffer = ''
  let completed = false

  try {
    while (true) {
      const { value, done } = await reader.read()

      if (done) {
        buffer += decoder.decode()
        break
      }

      buffer += decoder.decode(value, { stream: true })

      const events = buffer.split(/\r?\n\r?\n/)
      buffer = events.pop() ?? ''

      for (const rawEvent of events) {
        if (processEvent(rawEvent, onToken)) {
          completed = true
        }
      }
    }

    // Process a final event if the stream ended without a blank line.
    if (buffer.trim()) {
      processEvent(buffer, onToken)
    }

    if (!completed) {
      // A normal stream can also finish with [DONE].
      // Reaching EOF without an explicit done event is not necessarily
      // an error, because the backend may close the stream normally.
    }
  } finally {
    reader.releaseLock()
  }
}
