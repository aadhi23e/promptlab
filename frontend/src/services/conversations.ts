
import type {
  Conversation,
  ConversationMessage,
  CreateConversationPayload,
  SendMessagePayload,
} from '../types/conversation'

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ??
  'http://127.0.0.1:8000/api/v1'

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: {
      ...(options.body
        ? { 'Content-Type': 'application/json' }
        : {}),
      ...options.headers,
    },
  })

  if (!response.ok) {
    let message = `Request failed (${response.status})`

    try {
      const error = await response.json()

      if (Array.isArray(error.detail)) {
        message = error.detail
          .map((item: { loc?: unknown[]; msg?: string }) => {
            return `${item.loc?.join('.') ?? 'request'}: ${
              item.msg ?? 'Invalid value'
            }`
          })
          .join('\n')
      } else {
        message = error.detail ?? error.message ?? message
      }
    } catch {
      // Use the default message.
    }

    throw new Error(message)
  }

  if (response.status === 204) {
    return undefined as T
  }

  return response.json() as Promise<T>
}

// GET /conversations
export async function getConversations(): Promise<Conversation[]> {
  return request<Conversation[]>('/conversations')
}

// POST /conversations
export async function createConversation(
  payload: CreateConversationPayload = {},
): Promise<Conversation> {
  return request<Conversation>('/conversations', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

// GET /conversations/{id}
export async function getConversation(
  id: string,
): Promise<Conversation> {
  return request<Conversation>(
    `/conversations/${encodeURIComponent(id)}`,
  )
}

// PATCH /conversations/{id}
export async function updateConversation(
  id: string,
  title: string,
): Promise<Conversation> {
  return request<Conversation>(
    `/conversations/${encodeURIComponent(id)}`,
    {
      method: 'PATCH',
      body: JSON.stringify({ title }),
    },
  )
}

// DELETE /conversations/{id}
export async function deleteConversation(
  id: string,
): Promise<void> {
  return request<void>(
    `/conversations/${encodeURIComponent(id)}`,
    { method: 'DELETE' },
  )
}

// GET /conversations/{id}/messages
export async function getMessages(
  conversationId: string,
): Promise<ConversationMessage[]> {
  return request<ConversationMessage[]>(
    `/conversations/${encodeURIComponent(conversationId)}/messages`,
  )
}

// POST /conversations/{id}/messages
export async function sendConversationMessage(
  conversationId: string,
  payload: SendMessagePayload,
  onToken: (token: string) => void,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(
    `${API_BASE_URL}/conversations/${encodeURIComponent(
      conversationId,
    )}/messages`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'text/event-stream',
      },
      body: JSON.stringify(payload),
      signal,
    },
  )

  if (!response.ok) {
    let message = `Request failed (${response.status})`

    try {
      const error = await response.json()

      if (Array.isArray(error.detail)) {
        message = error.detail
          .map((item: { loc?: unknown[]; msg?: string }) => {
            return `${item.loc?.join('.') ?? 'request'}: ${
              item.msg ?? 'Invalid value'
            }`
          })
          .join('\n')
      } else {
        message = error.detail ?? error.message ?? message
      }
    } catch {
      // Use the default message.
    }

    throw new Error(message)
  }

  if (!response.body) {
    throw new Error('Backend did not return a streaming response.')
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()

  let buffer = ''
  let completed = false

  function processEvent(rawEvent: string) {
    const data = rawEvent
      .split(/\r?\n/)
      .filter((line) => line.startsWith('data:'))
      .map((line) => line.slice(5).trim())
      .join('\n')

    if (!data) return

    if (data === '[DONE]') {
      completed = true
      return
    }

    let event: {
      type?: string
      delta?: string
      error?: string
    }

    try {
      event = JSON.parse(data)
    } catch {
      throw new Error('Invalid streaming event received.')
    }

    if (event.type === 'error' || event.error) {
      throw new Error(event.error ?? 'Generation failed.')
    }

    if (event.type === 'delta' && typeof event.delta === 'string') {
      onToken(event.delta)
    }

    if (event.type === 'done') {
      completed = true
    }
  }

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

      for (const event of events) {
        processEvent(event)
      }
    }

    if (buffer.trim()) {
      processEvent(buffer)
    }

    if (!completed) {
      throw new Error('The generation stream ended unexpectedly.')
    }
  } finally {
    reader.releaseLock()
  }
}
