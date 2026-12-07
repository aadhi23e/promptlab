
import type {
  ProviderConnection,
  ProviderDraft,
  ProviderType,
  ConnectionStatus,
} from '../types/provider'

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ??
  'http://127.0.0.1:8000/api/v1'

interface BackendConnection {
  id: string
  name: string
  adapter: 'openai-compatible'
  base_url: string
  default_model: string | null
  timeout_seconds: number
  max_tokens_parameter: 'max_tokens' | 'max_completion_tokens'
  has_api_key: boolean
  created_at: string
  updated_at: string
}

interface ConnectionTestResult {
  success: boolean
  message: string
  models: string[]
}

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: {
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...options.headers,
    },
  })

  if (!response.ok) {
    let message = `Request failed (${response.status})`

    try {
      const error = await response.json()
      message = error.detail ?? error.message ?? message
    } catch {
      // Keep the default message.
    }

    throw new Error(message)
  }

  if (response.status === 204) {
    return undefined as T
  }

  return response.json() as Promise<T>
}

function detectProviderType(baseUrl: string): ProviderType {
  const url = baseUrl.toLowerCase()

  if (url.includes('localhost:11434') || url.includes('127.0.0.1:11434')) {
    return 'ollama'
  }

  if (url.includes('generativelanguage.googleapis.com')) {
    return 'gemini'
  }

  return 'openai-compatible'
}

function mapConnection(
  connection: BackendConnection,
  status: ConnectionStatus = 'disconnected',
  availableModels: string[] = [],
): ProviderConnection {
  return {
    id: connection.id,
    name: connection.name,
    type: detectProviderType(connection.base_url),
    adapter: connection.adapter,
    baseUrl: connection.base_url,
    defaultModel: connection.default_model ?? '',
    status,
    hasApiKey: connection.has_api_key,
    timeoutSeconds: connection.timeout_seconds,
    maxTokensParameter: connection.max_tokens_parameter,
    availableModels,
  }
}

function toBackendPayload(draft: ProviderDraft) {
  return {
    name: draft.name,
    adapter: 'openai-compatible',
    base_url: draft.baseUrl,
    default_model: draft.defaultModel || null,
    timeout_seconds: draft.timeoutSeconds,
    max_tokens_parameter: draft.maxTokensParameter ?? 'max_tokens',
    ...(draft.apiKey.trim()
      ? { api_key: draft.apiKey.trim() }
      : {}),
  }
}

export async function getProviders(): Promise<ProviderConnection[]> {
  const connections = await request<BackendConnection[]>('/connections')
  return connections.map((item) => mapConnection(item))
}

export async function createProvider(
  draft: ProviderDraft,
): Promise<ProviderConnection> {
  const connection = await request<BackendConnection>('/connections', {
    method: 'POST',
    body: JSON.stringify(toBackendPayload(draft)),
  })

  return mapConnection(connection)
}

export async function updateProvider(
  id: string,
  draft: ProviderDraft,
): Promise<ProviderConnection> {
  const connection = await request<BackendConnection>(
    `/connections/${encodeURIComponent(id)}`,
    {
      method: 'PATCH',
      body: JSON.stringify(toBackendPayload(draft)),
    },
  )

  return mapConnection(connection)
}

export async function deleteProvider(id: string): Promise<void> {
  await request<void>(`/connections/${encodeURIComponent(id)}`, {
    method: 'DELETE',
  })
}

export async function testProvider(
  id: string,
): Promise<ConnectionTestResult> {
  return request<ConnectionTestResult>(
    `/connections/${encodeURIComponent(id)}/test`,
    { method: 'POST' },
  )
}
