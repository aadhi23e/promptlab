
<script setup lang="ts">
import {
  computed,
  nextTick,
  onMounted,
  onUnmounted,
  ref,
  watch,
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

const isLoadingProviders = ref(false)
const isLoadingConversations = ref(false)
const isLoadingMessages = ref(false)
const isSending = ref(false)

const errorMessage = ref('')
const isRenaming = ref(false)
const renameValue = ref('')

const messagesContainer = ref<HTMLElement | null>(null)

let activeController: AbortController | null = null

const activeProvider = computed(() =>
  providers.value.find((item) => item.id === activeId.value),
)

const activeConversation = computed(() =>
  conversations.value.find(
    (item) => item.id === activeConversationId.value,
  ),
)


// --------------------------------------------------
// Provider loading
// --------------------------------------------------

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

    if (activeId.value) {
      localStorage.setItem(
        'promptlab-active-provider',
        activeId.value,
      )
    }
  } catch (error) {
    errorMessage.value =
      error instanceof Error
        ? error.message
        : 'Could not load providers.'
  } finally {
    isLoadingProviders.value = false
  }
}

function changeProvider() {
  if (isSending.value) return

  if (activeId.value) {
    localStorage.setItem(
      'promptlab-active-provider',
      activeId.value,
    )
  } else {
    localStorage.removeItem('promptlab-active-provider')
  }
}


// --------------------------------------------------
// Conversation loading
// --------------------------------------------------

async function loadConversations() {
  isLoadingConversations.value = true

  try {
    conversations.value = await getConversations()

    // Restore the most recent conversation if available.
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
  if (isSending.value) return

  errorMessage.value = ''
  messages.value = []

  try {
    const conversation = await createConversation({
      title: 'New conversation',
    })

    conversations.value.unshift(conversation)

    activeConversationId.value = conversation.id
  } catch (error) {
    errorMessage.value =
      error instanceof Error
        ? error.message
        : 'Could not create conversation.'
  }
}

async function openConversation(id: string) {
  if (isSending.value) return

  if (activeConversationId.value === id) return

  activeConversationId.value = id
  messages.value = []
  errorMessage.value = ''
  isLoadingMessages.value = true

  try {
    messages.value = await getMessages(id)

    await scrollToBottom()
  } catch (error) {
    errorMessage.value =
      error instanceof Error
        ? error.message
        : 'Could not load conversation messages.'
  } finally {
    isLoadingMessages.value = false
  }
}

async function removeConversation(id: string) {
  if (isSending.value) return

  const confirmed = window.confirm(
    'Are you sure you want to delete this conversation?',
  )

  if (!confirmed) return

  try {
    await deleteConversation(id)

    conversations.value = conversations.value.filter(
      (item) => item.id !== id,
    )

    if (activeConversationId.value === id) {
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
// Rename conversation
// --------------------------------------------------

function startRename() {
  if (!activeConversation.value || isSending.value) return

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
// Sending messages
// --------------------------------------------------

async function sendMessage() {
  const content = prompt.value.trim()
  const provider = activeProvider.value

  if (
    !content ||
    !provider ||
    isSending.value ||
    isLoadingProviders.value
  ) {
    return
  }

  errorMessage.value = ''

  // Create a conversation when the user sends their first message.
  let conversationId = activeConversationId.value

  if (!conversationId) {
    try {
      const conversation = await createConversation()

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

  // Display the user message immediately.
  const temporaryUserMessage: ConversationMessage = {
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

    temperature: temperature.value,
    max_tokens: maxTokens.value,
    top_p: null,
    top_k: null,
    reasoning_effort: null,

    created_at: new Date().toISOString(),
  }

  messages.value.push(temporaryUserMessage)

  prompt.value = ''

  // Display an assistant placeholder while streaming.
  const temporaryAssistantMessage: ConversationMessage = {
    ...temporaryUserMessage,
    id: crypto.randomUUID(),
    role: 'assistant',
    content: '',
    created_at: new Date().toISOString(),
  }

  messages.value.push(temporaryAssistantMessage)

  const assistantMessageId = temporaryAssistantMessage.id

  const controller = new AbortController()

  activeController = controller
  isSending.value = true

  try {
    await sendConversationMessage(
      conversationId,
      {
        connection_id: provider.id,
        model: provider.defaultModel || undefined,
        content,
        temperature: temperature.value,
        max_tokens: maxTokens.value,
        stream: true,
      },
      (token) => {
        const assistantMessage = messages.value.find(
          (item) => item.id === assistantMessageId,
        )

        if (assistantMessage) {
          assistantMessage.content += token
        }

        void scrollToBottom()
      },
      controller.signal,
    )

    // Reload persisted messages to get database IDs and metrics.
    messages.value = await getMessages(conversationId)

    // Refresh conversation list to get updated title and timestamp.
    conversations.value = await getConversations()

    await scrollToBottom()
  } catch (error) {
    if (error instanceof Error && error.name === 'AbortError') {
      // Reload persisted messages after stopping generation.
      try {
        messages.value = await getMessages(conversationId)
      } catch {
        // Keep the messages currently displayed.
      }

      return
    }

    errorMessage.value =
      error instanceof Error
        ? error.message
        : 'Something went wrong during generation.'

    // The backend saves partial assistant output when possible.
    try {
      messages.value = await getMessages(conversationId)
      conversations.value = await getConversations()
    } catch {
      // Preserve the current UI if refreshing fails.
    }
  } finally {
    isSending.value = false
    activeController = null
  }
}

function stopGeneration() {
  activeController?.abort()
}


// --------------------------------------------------
// Scrolling
// --------------------------------------------------

async function scrollToBottom() {
  await nextTick()

  const container = messagesContainer.value

  if (!container) return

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
  activeController?.abort()
  activeController = null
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
          title="New conversation"
          :disabled="isSending"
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

        <button
          v-for="conversation in conversations"
          :key="conversation.id"
          class="conversation-item"
          :class="{
            active: activeConversationId === conversation.id,
          }"
          :disabled="isSending"
          @click="openConversation(conversation.id)"
        >
          <MessageSquare :size="16" />

          <span class="conversation-name">
            {{ conversation.title }}
          </span>

          <button
            class="conversation-delete"
            title="Delete conversation"
            :disabled="isSending"
            @click.stop="removeConversation(conversation.id)"
          >
            <Trash2 :size="14" />
          </button>
        </button>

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
            :disabled="isSending || isLoadingProviders"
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
                title="Save title"
                @click="saveRename"
              >
                <Check :size="16" />
              </button>

              <button
                class="icon-button"
                title="Cancel"
                @click="isRenaming = false"
              >
                <X :size="16" />
              </button>
            </template>

            <button
              v-else
              class="icon-button"
              title="Rename conversation"
              :disabled="isSending"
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

            <span class="message-role">
              {{ message.role === 'user' ? 'You' : 'Assistant' }}
            </span>

            <p v-if="message.content">
              {{ message.content }}
            </p>

            <span
              v-else-if="
                message.role === 'assistant' && isSending
              "
              class="generation-indicator"
            >
              Generating...
            </span>

            <div
              v-if="
                message.role === 'assistant' &&
                message.total_tokens !== null &&
                message.total_tokens !== undefined
              "
              class="message-metadata"
            >
              <span>
                {{ message.total_tokens }} tokens
              </span>

              <span
                v-if="message.tokens_per_second !== null"
              >
                {{ message.tokens_per_second.toFixed(1) }} tokens/s
              </span>

              <span
                v-if="message.latency_ms !== null"
              >
                {{ message.latency_ms.toFixed(0) }} ms
              </span>
            </div>

          </div>
        </div>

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
          :disabled="
            isSending ||
            !activeProvider ||
            isLoadingProviders
          "
          @keydown.enter.exact.prevent="sendMessage"
        />

        <div class="composer-bottom">

          <span class="composer-hint">
            Enter to send · Shift + Enter for a new line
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
          :disabled="isSending"
        />

        <small>
          Controls randomness in model responses.
        </small>

      </label>


      <label class="field">

        <span>Max tokens</span>

        <input
          v-model.number="maxTokens"
          type="number"
          min="1"
          max="16384"
          :disabled="isSending"
        />

        <small>
          Maximum response length.
        </small>

      </label>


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
