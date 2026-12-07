
export type MessageRole = 'system' | 'user' | 'assistant'

export interface Conversation {
  id: string
  title: string
  connection_id: string | null
  model: string | null
  created_at: string
  updated_at: string
}

export interface ConversationMessage {
  id: string
  role: MessageRole
  content: string

  model: string | null
  connection_id: string | null

  prompt_tokens: number | null
  completion_tokens: number | null
  total_tokens: number | null

  latency_ms: number | null
  time_to_first_token_ms: number | null
  generation_duration_ms: number | null
  tokens_per_second: number | null

  estimated_cost: number | null
  finish_reason: string | null

  temperature: number | null
  max_tokens: number | null
  top_p: number | null
  top_k: number | null
  reasoning_effort: string | null

  created_at: string
}

export interface CreateConversationPayload {
  title?: string
}

export interface SendMessagePayload {
  connection_id: string
  model?: string
  content: string
  temperature: number
  max_tokens: number
  top_p?: number
  top_k?: number
  reasoning_effort?: string
  stream: boolean
}
