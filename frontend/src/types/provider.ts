
export type ProviderType = 'ollama' | 'gemini' | 'openai-compatible'

export type ConnectionStatus =
  | 'connected'
  | 'disconnected'
  | 'checking'
  | 'error'

export interface ProviderConnection {
  id: string
  name: string
  type: ProviderType
  adapter: 'openai-compatible'
  baseUrl: string
  defaultModel: string
  status: ConnectionStatus
  hasApiKey: boolean
  timeoutSeconds: number
  maxTokensParameter: 'max_tokens' | 'max_completion_tokens'
  availableModels: string[]
}

export interface ProviderDraft {
  name: string
  type: ProviderType
  baseUrl: string
  defaultModel: string
  apiKey: string
  timeoutSeconds: number
  maxTokensParameter?: 'max_tokens' | 'max_completion_tokens'
}

export const providerPresets = {
  ollama: {
    name: 'Ollama',
    baseUrl: 'http://localhost:11434/v1',
    defaultModel: 'llama3.2:3b',
  },
  gemini: {
    name: 'Google Gemini',
    baseUrl: 'https://generativelanguage.googleapis.com/v1beta/openai',
    defaultModel: 'gemini-3.5-flash',
  },
  'openai-compatible': {
    name: 'Custom provider',
    baseUrl: 'http://localhost:8000/v1',
    defaultModel: '',
  },
} satisfies Record<
  ProviderType,
  { name: string; baseUrl: string; defaultModel: string }
>
