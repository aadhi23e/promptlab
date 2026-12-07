<script setup lang="ts">
import {
  computed,
  nextTick,
  onMounted,
  onUnmounted,
  reactive,
  ref,
} from 'vue'

import {
  Bot,
  Send,
  Server,
  Sparkles,
  User,
  Square,
  Plus,
  Trash2,
  MessageSquare,
  Pencil,
  Check,
  X,
  RefreshCw,
} from 'lucide-vue-next'

import { getProviders } from '../services/providers'

import {
  getConversations,
  createConversation,
  getMessages,
  sendConversationMessage,
  deleteConversation,
  updateConversation,
} from '../services/conversations'

import type { ProviderConnection } from '../types/provider'

import type {
  Conversation,
  ConversationMessage,
} from '../types/conversation'


// --------------------------------------------------
// Types
// --------------------------------------------------

type LiveGeneration = {
  controller: AbortController
  userMessage: ConversationMessage
  assistantMessage: ConversationMessage
  status: 'generating' | 'stopped' | 'error'
  startedAt: number
}


// --------------------------------------------------
// State
// --------------------------------------------------

const providers = ref<ProviderConnection[]>([])
const conversations = ref<Conversation[]>([])
const messages = ref<ConversationMessage[]>([])

const activeId = ref(
  localStorage.getItem('promptlab-active-provider') || '',
)

const activeConversationId = ref<string | null>(null)

const prompt = ref('')

const temperature = ref(0.7)
const maxTokens = ref(1000)
const topP = ref<number | null>(1)
const topK = ref<number | null>(null)
const reasoningEffort = ref('')

const isLoadingProviders = ref(false)
const isLoadingConversations = ref(false)
const isLoadingMessages = ref(false)

const errorMessage = ref('')
const isRenaming = ref(false)
const renameValue = ref('')

const messagesContainer = ref<HTMLElement | null>(null)

// Each conversation owns its own generation list.
// Different conversations can generate simultaneously.
const liveGenerations = reactive(
  new Map<string, LiveGeneration[]>(),
)

let messageLoadVersion = 0


// --------------------------------------------------
// Generation helpers
// --------------------------------------------------

function getGenerations(conversationId: string) {
  return liveGenerations.get(conversationId) ?? []
}

function getActiveGeneration(
  conversationId: string | null,
) {
  if (!conversationId) return undefined

  return getGenerations(conversationId).find(
    (generation) => generation.status === 'generating',
  )
}

function addGeneration(
  conversationId: string,
  generation: LiveGeneration,
) {
  liveGenerations.set(conversationId, [
    ...getGenerations(conversationId),
    generation,
  ])
}

// Remove by message ID rather than object identity.
// Vue reactive Maps can return proxied objects.
function removeGeneration(
  conversationId: string,
  generation: LiveGeneration,
) {
  const remaining = getGenerations(conversationId).filter(
    (item) =>
      item.assistantMessage.id !== generation.assistantMessage.id,
  )

  if (remaining.length > 0) {
    liveGenerations.set(conversationId, remaining)
  } else {
    liveGenerations.delete(conversationId)
  }
}

const activeGeneration = computed(() =>
  getActiveGeneration(activeConversationId.value),
)

// Only the selected conversation controls its Send/Stop button.
const isSending = computed(
  () => activeGeneration.value !== undefined,
)

const backgroundGenerationCount = computed(() => {
  let count = 0

  for (const [conversationId, generations] of liveGenerations) {
    if (conversationId === activeConversationId.value) continue

    count += generations.filter(
      (generation) => generation.status === 'generating',
    ).length
  }

  return count
})

const isGeneratingInBackground = computed(
  () => backgroundGenerationCount.value > 0,
)

function isMessageGenerating(message: ConversationMessage) {
  if (!activeConversationId.value) return false

  return getGenerations(activeConversationId.value).some(
    (generation) =>
      generation.assistantMessage.id === message.id &&
      generation.status === 'generating',
  )
}


// --------------------------------------------------
// Provider state
// --------------------------------------------------

const activeProvider = computed(() =>
  providers.value.find((item) => item.id === activeId.value),
)

const activeConversation = computed(() =>
  conversations.value.find(
    (item) => item.id === activeConversationId.value,
  ),
)

function changeProvider() {
  if (activeId.value) {
    localStorage.setItem(
      'promptlab-active-provider',
      activeId.value,
    )
  } else {
    localStorage.removeItem('promptlab-active-provider')
  }
}

async function loadProviders() {
  isLoadingProviders.value = true
  errorMessage.value = ''

  try {
    providers.value = await getProviders()

    const savedProviderExists = providers.value.some(
      (item) => item.id === activeId.value,
    )

    if (!savedProviderExists) {
      activeId.value = providers.value[0]?.id ?? ''
    }

    changeProvider()
  } catch (error) {
    errorMessage.value =
      error instanceof Error
        ? error.message
        : 'Could not load providers.'
  } finally {
    isLoadingProviders.value = false
  }
}


// --------------------------------------------------
// Conversation state
// --------------------------------------------------

async function loadConversations() {
  isLoadingConversations.value = true

  try {
    conversations.value = await getConversations()

    if (
      !activeConversationId.value &&
      conversations.value.length > 0
    ) {
      await openConversation(conversations.value[0].id)
    }
  } catch (error) {
    errorMessage.value =
      error instanceof Error
        ? error.message
        : 'Could not load conversations.'
  } finally {
    isLoadingConversations.value = false
  }
}

async function createNewConversation() {
  errorMessage.value = ''

  try {
    const conversation = await createConversation({
      title: 'New conversation',
    })

    conversations.value.unshift(conversation)

    messageLoadVersion++
    activeConversationId.value = conversation.id
    messages.value = []
    prompt.value = ''
    isRenaming.value = false

    await scrollToBottom(true)
  } catch (error) {
    errorMessage.value =
      error instanceof Error
        ? error.message
        : 'Could not create conversation.'
  }
}


// Preserve local partial responses when switching conversations.
// This is useful when the backend is still saving a stopped stream.
function mergeLiveMessages(
  conversationId: string,
  persisted: ConversationMessage[],
): ConversationMessage[] {
  const result = [...persisted]

  const generations = [...getGenerations(conversationId)].sort(
    (a, b) => a.startedAt - b.startedAt,
  )

  for (const generation of generations) {
    const userAlreadySaved = result.some(
      (message) =>
        message.role === 'user' &&
        message.content === generation.userMessage.content &&
        Math.abs(
          new Date(message.created_at).getTime() -
          new Date(generation.userMessage.created_at).getTime(),
        ) < 5 * 60 * 1000,
    )

    if (!userAlreadySaved) {
      result.push(generation.userMessage)
    }

    const assistantAlreadySaved = result.some(
      (message) =>
        message.role === 'assistant' &&
        message.content === generation.assistantMessage.content &&
        message.content.length > 0,
    )

    if (
      !assistantAlreadySaved &&
      (
        generation.assistantMessage.content ||
        generation.status === 'generating' ||
        generation.status === 'stopped' ||
        generation.status === 'error'
      )
    ) {
      result.push(generation.assistantMessage)
    }
  }

  return result
}

async function openConversation(id: string) {
  if (activeConversationId.value === id) return

  activeConversationId.value = id
  messages.value = []
  prompt.value = ''
  errorMessage.value = ''
  isRenaming.value = false

  const requestVersion = ++messageLoadVersion

  isLoadingMessages.value = true

  try {
    const persisted = await getMessages(id)

    if (
      requestVersion !== messageLoadVersion ||
      activeConversationId.value !== id
    ) {
      return
    }

    messages.value = mergeLiveMessages(id, persisted)

    await scrollToBottom(true)
  } catch (error) {
    if (
      requestVersion === messageLoadVersion &&
      activeConversationId.value === id
    ) {
      errorMessage.value =
        error instanceof Error
          ? error.message
          : 'Could not load conversation messages.'
    }
  } finally {
    if (requestVersion === messageLoadVersion) {
      isLoadingMessages.value = false
    }
  }
}

async function removeConversation(id: string) {
  if (getActiveGeneration(id)) {
    errorMessage.value =
      'Stop this conversation’s generation before deleting it.'
    return
  }

  const confirmed = window.confirm(
    'Are you sure you want to delete this conversation?',
  )

  if (!confirmed) return

  try {
    await deleteConversation(id)

    conversations.value = conversations.value.filter(
      (item) => item.id !== id,
    )

    liveGenerations.delete(id)

    if (activeConversationId.value === id) {
      messageLoadVersion++
      activeConversationId.value = null
      messages.value = []

      if (conversations.value.length > 0) {
        await openConversation(conversations.value[0].id)
      }
    }
  } catch (error) {
    errorMessage.value =
      error instanceof Error
        ? error.message
        : 'Could not delete conversation.'
  }
}


// --------------------------------------------------
// Rename
// --------------------------------------------------

function startRename() {
  if (!activeConversation.value) return

  renameValue.value = activeConversation.value.title
  isRenaming.value = true
}

async function saveRename() {
  const conversation = activeConversation.value
  const title = renameValue.value.trim()

  if (!conversation || !title) return

  try {
    const updated = await updateConversation(
      conversation.id,
      title,
    )

    conversations.value = conversations.value.map((item) =>
      item.id === updated.id ? updated : item,
    )

    isRenaming.value = false
  } catch (error) {
    errorMessage.value =
      error instanceof Error
        ? error.message
        : 'Could not rename conversation.'
  }
}


// --------------------------------------------------
// Message generation
// --------------------------------------------------

async function sendMessage() {
  const content = prompt.value.trim()
  const provider = activeProvider.value

  if (
    !content ||
    !provider ||
    isLoadingProviders.value
  ) {
    return
  }

  let conversationId = activeConversationId.value

  // Create a conversation automatically if none is selected.
  if (!conversationId) {
    try {
      const conversation = await createConversation({
        title: content.slice(0, 60) || 'New conversation',
      })

      conversations.value.unshift(conversation)
      activeConversationId.value = conversation.id
      conversationId = conversation.id
    } catch (error) {
      errorMessage.value =
        error instanceof Error
          ? error.message
          : 'Could not create conversation.'

      return
    }
  }

  if (getActiveGeneration(conversationId)) {
    return
  }

  errorMessage.value = ''

  // Capture settings at request start.
  // Changes made during generation apply to the next request.
  const settings = {
    temperature: temperature.value,
    max_tokens: maxTokens.value,
    top_p: topP.value ?? undefined,
    top_k: topK.value ?? undefined,
    reasoning_effort: reasoningEffort.value || undefined,
  }

  const createdAt = new Date().toISOString()

  const userMessage: ConversationMessage = {
    id: crypto.randomUUID(),
    role: 'user',
    content,

    model: provider.defaultModel || null,
    connection_id: provider.id,

    prompt_tokens: null,
    completion_tokens: null,
    total_tokens: null,

    latency_ms: null,
    time_to_first_token_ms: null,
    generation_duration_ms: null,
    tokens_per_second: null,

    estimated_cost: null,
    finish_reason: null,

    temperature: settings.temperature,
    max_tokens: settings.max_tokens,
    top_p: settings.top_p ?? null,
    top_k: settings.top_k ?? null,
    reasoning_effort: settings.reasoning_effort ?? null,

    created_at: createdAt,
  }

  const assistantMessage: ConversationMessage = {
    ...userMessage,
    id: crypto.randomUUID(),
    role: 'assistant',
    content: '',
    created_at: new Date().toISOString(),
  }

  // Make the generation reactive so token updates render immediately.
  const generation = reactive<LiveGeneration>({
    controller: new AbortController(),
    userMessage,
    assistantMessage,
    status: 'generating',
    startedAt: Date.now(),
  })

  addGeneration(conversationId, generation)

  if (activeConversationId.value === conversationId) {
    messages.value.push(userMessage, assistantMessage)
  }

  prompt.value = ''

  await scrollToBottom(true)

  try {
    await sendConversationMessage(
      conversationId,
      {
        connection_id: provider.id,
        model: provider.defaultModel || undefined,
        content,
        ...settings,
        stream: true,
      },
      (token) => {
        // Check the scroll position before adding the new token.
        const shouldStickToBottom =
          activeConversationId.value === conversationId &&
          isNearBottom()

        generation.assistantMessage.content += token

        if (shouldStickToBottom) {
          void scrollToBottom(true)
        }
      },
      generation.controller.signal,
    )

    // The server has completed the stream.
    // Fetch persisted messages and generation metrics.
    const persisted = await getMessages(conversationId)

    removeGeneration(conversationId, generation)

    if (activeConversationId.value === conversationId) {
      messages.value = persisted
      await scrollToBottom()
    }

    conversations.value = await getConversations()
  } catch (error) {
    if (
      error instanceof Error &&
      error.name === 'AbortError'
    ) {
      generation.status = 'stopped'

      // Keep the local partial response available.
      // The backend may still be saving its partial assistant message.
      try {
        const persisted = await getMessages(conversationId)

        if (activeConversationId.value === conversationId) {
          messages.value = mergeLiveMessages(
            conversationId,
            persisted,
          )
        }
      } catch {
        // Keep the local partial response.
      }

      return
    }

    generation.status = 'error'

    if (activeConversationId.value === conversationId) {
      errorMessage.value =
        error instanceof Error
          ? error.message
          : 'Something went wrong during generation.'

      try {
        const persisted = await getMessages(conversationId)

        messages.value = mergeLiveMessages(
          conversationId,
          persisted,
        )
      } catch {
        // Preserve the current partial response.
      }
    }
  }
}

function stopGeneration() {
  // Abort only the selected conversation's active request.
  const generation = activeGeneration.value

  if (!generation) return

  generation.controller.abort()
}


// --------------------------------------------------
// Time and generation metrics
// --------------------------------------------------

const relativeTimeFormatter = new Intl.RelativeTimeFormat(
  undefined,
  { numeric: 'auto' },
)

function formatRelativeTime(value: string | null | undefined) {
  if (!value) return ''

  const timestamp = new Date(value).getTime()

  if (!Number.isFinite(timestamp)) return ''

  const seconds = Math.round((timestamp - Date.now()) / 1000)
  const absolute = Math.abs(seconds)

  if (absolute < 60) {
    return relativeTimeFormatter.format(seconds, 'second')
  }

  const minutes = Math.round(seconds / 60)

  if (Math.abs(minutes) < 60) {
    return relativeTimeFormatter.format(minutes, 'minute')
  }

  const hours = Math.round(minutes / 60)

  if (Math.abs(hours) < 24) {
    return relativeTimeFormatter.format(hours, 'hour')
  }

  const days = Math.round(hours / 24)

  if (Math.abs(days) < 30) {
    return relativeTimeFormatter.format(days, 'day')
  }

  const months = Math.round(days / 30)

  if (Math.abs(months) < 12) {
    return relativeTimeFormatter.format(months, 'month')
  }

  return relativeTimeFormatter.format(
    Math.round(days / 365),
    'year',
  )
}

function formatFullDate(value: string | null | undefined) {
  if (!value) return ''

  const date = new Date(value)

  if (!Number.isFinite(date.getTime())) return ''

  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'full',
    timeStyle: 'medium',
  }).format(date)
}

function formatDuration(value: number | null | undefined) {
  if (value == null || !Number.isFinite(value)) return ''

  if (value < 1000) {
    return `${Math.round(value)} ms`
  }

  const seconds = value / 1000

  if (seconds < 60) {
    return `${seconds.toFixed(2)} s`
  }

  const minutes = Math.floor(seconds / 60)
  const remainingSeconds = Math.round(seconds % 60)

  return `${minutes}m ${remainingSeconds}s`
}


// --------------------------------------------------
// Scrolling
// --------------------------------------------------

function isNearBottom() {
  const container = messagesContainer.value

  if (!container) return true

  const distance =
    container.scrollHeight -
    container.scrollTop -
    container.clientHeight

  return distance < 120
}

async function scrollToBottom(force = false) {
  await nextTick()

  const container = messagesContainer.value

  if (!container) return
  if (!force && !isNearBottom()) return

  container.scrollTo({
    top: container.scrollHeight,
    behavior: 'smooth',
  })
}


// --------------------------------------------------
// Lifecycle
// --------------------------------------------------

onMounted(async () => {
  await loadProviders()
  await loadConversations()
})

onUnmounted(() => {
  // Abort all active streams when leaving the Playground.
  for (const generations of liveGenerations.values()) {
    for (const generation of generations) {
      if (generation.status === 'generating') {
        generation.controller.abort()
      }
    }
  }
})
</script>


<template>
  <div class="playground-layout">

    <!-- Conversation sidebar -->
    <aside class="conversation-panel">
      <div class="conversation-header">
        <div>
          <h3>Conversations</h3>
          <span>{{ conversations.length }} saved</span>
        </div>

        <button
          class="icon-button"
          type="button"
          title="New conversation"
          @click="createNewConversation"
        >
          <Plus :size="18" />
        </button>
      </div>

      <div class="conversation-list">
        <div
          v-if="isLoadingConversations"
          class="conversation-loading"
        >
          <RefreshCw :size="16" />
          Loading conversations...
        </div>

        <div
          v-for="conversation in conversations"
          :key="conversation.id"
          class="conversation-item"
          :class="{
            active: activeConversationId === conversation.id,
          }"
        >
          <button
            class="conversation-open"
            type="button"
            @click="openConversation(conversation.id)"
          >
            <MessageSquare :size="16" />

            <span class="conversation-name">
              {{ conversation.title }}
            </span>
          </button>

          <button
            class="conversation-delete"
            type="button"
            title="Delete conversation"
            :disabled="!!getActiveGeneration(conversation.id)"
            @click="removeConversation(conversation.id)"
          >
            <Trash2 :size="14" />
          </button>
        </div>

        <div
          v-if="
            !isLoadingConversations &&
            conversations.length === 0
          "
          class="conversation-empty"
        >
          No conversations yet.
          <br />
          Start a new chat.
        </div>
      </div>
    </aside>


    <!-- Main chat -->
    <section class="chat-panel">

      <!-- Toolbar -->
      <div class="playground-toolbar">
        <div class="toolbar-provider">
          <Server :size="17" />

          <select
            v-model="activeId"
            :disabled="isLoadingProviders"
            @change="changeProvider"
          >
            <option value="" disabled>
              Select a provider
            </option>

            <option
              v-for="provider in providers"
              :key="provider.id"
              :value="provider.id"
            >
              {{ provider.name }}
            </option>
          </select>
        </div>

        <span
          v-if="activeProvider"
          class="model-label"
        >
          {{ activeProvider.defaultModel || 'No model selected' }}
        </span>

        <RouterLink
          v-else
          to="/providers"
          class="text-link"
        >
          Configure provider
        </RouterLink>

        <div class="conversation-actions">
          <template v-if="activeConversation">
            <template v-if="isRenaming">
              <input
                v-model="renameValue"
                class="rename-input"
                maxlength="200"
                @keydown.enter="saveRename"
                @keydown.esc="isRenaming = false"
              />

              <button
                class="icon-button"
                type="button"
                title="Save title"
                @click="saveRename"
              >
                <Check :size="16" />
              </button>

              <button
                class="icon-button"
                type="button"
                title="Cancel"
                @click="isRenaming = false"
              >
                <X :size="16" />
              </button>
            </template>

            <button
              v-else
              class="icon-button"
              type="button"
              title="Rename conversation"
              @click="startRename"
            >
              <Pencil :size="16" />
            </button>
          </template>
        </div>
      </div>


      <!-- Messages -->
      <div
        ref="messagesContainer"
        class="chat-messages"
      >
        <div
          v-if="isLoadingMessages"
          class="welcome"
        >
          <RefreshCw :size="22" />
          <p>Loading conversation...</p>
        </div>

        <div
          v-else-if="messages.length === 0"
          class="welcome"
        >
          <div class="welcome-icon">
            <Sparkles :size="27" />
          </div>

          <h2>Experiment with intelligence.</h2>

          <p>
            Select a provider, configure your parameters and
            start experimenting with language models.
          </p>

          <RouterLink
            to="/providers"
            class="text-link"
          >
            Manage provider connections →
          </RouterLink>
        </div>

        <div
          v-for="message in messages"
          :key="message.id"
          class="message"
          :class="message.role"
        >
          <div class="message-avatar">
            <User
              v-if="message.role === 'user'"
              :size="17"
            />

            <Bot
              v-else
              :size="17"
            />
          </div>

          <div class="message-body">
            <div class="message-heading">
              <span class="message-role">
                {{ message.role === 'user' ? 'You' : 'Assistant' }}
              </span>

              <time
                v-if="message.created_at"
                class="message-time"
                :datetime="message.created_at"
                :title="formatFullDate(message.created_at)"
              >
                {{ formatRelativeTime(message.created_at) }}
              </time>
            </div>

            <p v-if="message.content">
              {{ message.content }}
            </p>

            <span
              v-else-if="isMessageGenerating(message)"
              class="generation-indicator"
            >
              Generating...
            </span>

            <span
              v-else-if="
                message.role === 'assistant' &&
                message.finish_reason === null &&
                !getGenerations(activeConversationId || '').some(
                  (generation) =>
                    generation.assistantMessage.id === message.id &&
                    generation.status !== 'generating'
                )
              "
              class="generation-indicator"
            >
              Waiting for response...
            </span>

            <div
              v-if="
                message.role === 'assistant' &&
                (
                  message.total_tokens != null ||
                  message.tokens_per_second != null ||
                  message.generation_duration_ms != null ||
                  message.time_to_first_token_ms != null ||
                  message.latency_ms != null
                )
              "
              class="message-metadata"
            >
              <span v-if="message.total_tokens != null">
                {{ message.total_tokens }} tokens
              </span>

              <span v-if="message.tokens_per_second != null">
                {{ message.tokens_per_second.toFixed(1) }} tokens/s
              </span>

              <span v-if="message.generation_duration_ms != null">
                Generated in {{ formatDuration(message.generation_duration_ms) }}
              </span>

              <span v-if="message.time_to_first_token_ms != null">
                First token {{ formatDuration(message.time_to_first_token_ms) }}
              </span>

              <span v-if="message.latency_ms != null">
                {{ formatDuration(message.latency_ms) }} latency
              </span>
            </div>
          </div>
        </div>
      </div>


      <!-- Background generation notice -->
      <div
        v-if="isGeneratingInBackground"
        class="background-generation-notice"
      >
        A response is still generating in another conversation.
        You can continue browsing while it finishes.
      </div>


      <!-- Error -->
      <div
        v-if="errorMessage"
        class="error-message"
        role="alert"
      >
        {{ errorMessage }}
      </div>


      <!-- Composer -->
      <form
        class="composer"
        @submit.prevent="sendMessage"
      >
        <textarea
          v-model="prompt"
          placeholder="Send a message to your model..."
          rows="3"
          :disabled="!activeProvider || isLoadingProviders"
          @keydown.enter.exact.prevent="sendMessage"
        />

        <div class="composer-bottom">
          <span class="composer-hint">
            <template v-if="isSending">
              Generating in this conversation · You can switch conversations
            </template>

            <template v-else>
              Enter to send · Shift + Enter for a new line
            </template>
          </span>

          <button
            v-if="isSending"
            class="button button-primary send-button"
            type="button"
            @click="stopGeneration"
          >
            <Square :size="15" />
            Stop
          </button>

          <button
            v-else
            class="button button-primary send-button"
            type="submit"
            :disabled="
              !prompt.trim() ||
              !activeProvider ||
              isLoadingProviders
            "
          >
            <Send :size="16" />
            Send
          </button>
        </div>
      </form>
    </section>


    <!-- Generation settings -->
    <aside class="settings-panel">
      <div class="settings-title">
        <Sparkles :size="17" />
        <h3>Generation settings</h3>
      </div>

      <!-- Temperature -->
      <label class="field">
        <span>
          Temperature
          <strong>{{ temperature.toFixed(1) }}</strong>
        </span>

        <input
          v-model.number="temperature"
          type="range"
          min="0"
          max="2"
          step="0.1"
        />

        <small>
          Controls randomness in model responses.
        </small>
      </label>

      <!-- Max tokens -->
      <label class="field">
        <span>Max tokens</span>

        <input
          v-model.number="maxTokens"
          type="number"
          min="1"
          max="16384"
        />

        <small>
          Maximum response length.
        </small>
      </label>

      <!-- Top P -->
      <label class="field">
        <span>
          Top P
          <strong>{{ topP?.toFixed(2) ?? 'Default' }}</strong>
        </span>

        <input
          v-model.number="topP"
          type="range"
          min="0.01"
          max="1"
          step="0.01"
        />

        <small>
          Controls nucleus sampling. Set to 1 for the full distribution.
        </small>
      </label>

      <!-- Top K -->
      <label class="field">
        <span>Top K</span>

        <input
          v-model.number="topK"
          type="number"
          min="1"
          max="1000"
          placeholder="Provider default"
        />

        <small>
          Optional sampling limit. Provider support varies.
        </small>
      </label>

      <!-- Reasoning effort -->
      <label class="field">
        <span>Reasoning effort</span>

        <select v-model="reasoningEffort">
          <option value="">Provider default</option>
          <option value="minimal">Minimal</option>
          <option value="low">Low</option>
          <option value="medium">Medium</option>
          <option value="high">High</option>
        </select>

        <small>
          Only supported by compatible providers and models.
        </small>
      </label>

      <!-- Provider information -->
      <div class="settings-note">
        <span>Current connection</span>

        <strong>
          {{ activeProvider?.name || 'Not selected' }}
        </strong>

        <small>
          {{
            activeProvider?.defaultModel ||
            'Choose a provider to begin.'
          }}
        </small>
      </div>
    </aside>
  </div>
</template>


<style scoped>
/* --------------------------------------------------
   Main layout
-------------------------------------------------- */

.playground-layout {
  display: grid;
  grid-template-columns: 250px minmax(0, 1fr) 280px;
  width: 100%;
  height: 100%;
  min-height: 0;
  overflow: hidden;
}

.conversation-panel,
.settings-panel {
  min-width: 0;
  min-height: 0;
  overflow-y: auto;
}

.chat-panel {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  height: 100%;
  overflow: hidden;
}


/* --------------------------------------------------
   Conversation sidebar
-------------------------------------------------- */

.conversation-list {
  min-height: 0;
  overflow-y: auto;
}

.conversation-item {
  display: flex;
  align-items: center;
  min-width: 0;
}

.conversation-open {
  display: flex;
  align-items: center;
  flex: 1;
  min-width: 0;
}

.conversation-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.conversation-delete {
  flex: 0 0 auto;
}


/* --------------------------------------------------
   Chat toolbar
-------------------------------------------------- */

.playground-toolbar {
  flex: 0 0 auto;
  min-width: 0;
}


/* --------------------------------------------------
   Chat messages and scrolling
-------------------------------------------------- */

.chat-messages {
  flex: 1 1 0;
  min-height: 0;
  min-width: 0;
  overflow-y: auto;
  overflow-x: hidden;
  overscroll-behavior-y: contain;
  scrollbar-width: thin;
  scrollbar-color: #55545f transparent;
  padding-right: 8px;
}

/* Chromium scrollbar */
.chat-messages::-webkit-scrollbar {
  width: 8px;
}

.chat-messages::-webkit-scrollbar-track {
  background: transparent;
}

.chat-messages::-webkit-scrollbar-thumb {
  background: #55545f;
  border-radius: 8px;
}

.chat-messages::-webkit-scrollbar-thumb:hover {
  background: #777582;
}


/* --------------------------------------------------
   Messages
-------------------------------------------------- */

.message {
  min-width: 0;
}

.message-body {
  min-width: 0;
  overflow-wrap: anywhere;
}

.message-body p {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.message-heading {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 9px;
  margin-bottom: 6px;
}

.message-time {
  color: var(--text-muted, #85838f);
  font-size: 11px;
  cursor: help;
}

.message-metadata {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px 14px;
  margin-top: 10px;
  color: var(--text-muted, #85838f);
  font-size: 11px;
}

.message-metadata span {
  white-space: nowrap;
}

.generation-indicator {
  display: inline-flex;
  align-items: center;
  opacity: 0.7;
}


/* --------------------------------------------------
   Background generation notice
-------------------------------------------------- */

.background-generation-notice {
  flex: 0 0 auto;
  padding: 8px 14px;
  color: var(--text-muted, #85838f);
  font-size: 12px;
}


/* --------------------------------------------------
   Composer
-------------------------------------------------- */

.composer {
  flex: 0 0 auto;
  min-width: 0;
}

.composer textarea {
  display: block;
  width: 100%;
  max-width: 100%;
  resize: vertical;
  box-sizing: border-box;
}

.composer-bottom {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.composer-hint {
  min-width: 0;
}

.send-button {
  flex: 0 0 auto;
}


/* --------------------------------------------------
   Generation settings
-------------------------------------------------- */

.settings-panel {
  scrollbar-width: thin;
  scrollbar-color: #55545f transparent;
}


/* --------------------------------------------------
   Responsive layout
-------------------------------------------------- */

@media (max-width: 1100px) {
  .playground-layout {
    grid-template-columns: 220px minmax(0, 1fr);
  }

  .settings-panel {
    display: none;
  }
}

@media (max-width: 700px) {
  .playground-layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .conversation-panel {
    display: none;
  }
}
</style>