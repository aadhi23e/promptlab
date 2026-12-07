
<script setup lang="ts">
import {
  Cloud,
  Server,
  MoreHorizontal,
  Pencil,
  Trash2,
  CircleCheck,
  CircleAlert,
  CircleDashed,
  LoaderCircle,
  KeyRound,
} from 'lucide-vue-next'
import type { ProviderConnection } from '../../types/provider'

defineProps<{
  provider: ProviderConnection
  active?: boolean
}>()

const emit = defineEmits<{
  edit: [provider: ProviderConnection]
  delete: [provider: ProviderConnection]
  test: [provider: ProviderConnection]
  select: [provider: ProviderConnection]
}>()

function statusLabel(status: ProviderConnection['status']) {
  const labels = {
    connected: 'Connected',
    disconnected: 'Not tested',
    checking: 'Testing',
    error: 'Connection failed',
  }

  return labels[status]
}
</script>

<template>
  <article class="provider-card" :class="{ selected: active }">
    <div class="provider-card-top">
      <div class="provider-identity">
        <div
          class="provider-icon"
          :class="provider.type"
        >
          <Server v-if="provider.type === 'ollama'" :size="21" />
          <Cloud v-else :size="21" />
        </div>

        <div class="provider-info">
          <h3>{{ provider.name }}</h3>
          <span class="provider-type">
            {{
              provider.type === 'ollama'
                ? 'LOCAL PROVIDER'
                : provider.type === 'gemini'
                  ? 'GOOGLE CLOUD'
                  : 'CUSTOM ENDPOINT'
            }}
          </span>
        </div>
      </div>

      <div class="provider-menu">
        <button
          class="icon-button"
          title="Edit"
          @click="emit('edit', provider)"
        >
          <Pencil :size="16" />
        </button>
        <button
          class="icon-button danger-hover"
          title="Delete"
          @click="emit('delete', provider)"
        >
          <Trash2 :size="16" />
        </button>
      </div>
    </div>

    <div class="provider-details">
      <div class="detail-row">
        <span>Endpoint</span>
        <code>{{ provider.baseUrl }}</code>
      </div>
      <div class="detail-row">
        <span>Default model</span>
        <strong>{{ provider.defaultModel || 'Not configured' }}</strong>
      </div>
      <div class="detail-row">
        <span>API key</span>
        <span class="key-status">
          <KeyRound :size="13" />
          {{ provider.hasApiKey ? 'Configured (demo)' : 'Not required' }}
        </span>
      </div>
    </div>

    <div class="provider-card-bottom">
      <div class="connection-status" :class="provider.status">
        <CircleCheck v-if="provider.status === 'connected'" :size="15" />
        <CircleAlert v-else-if="provider.status === 'error'" :size="15" />
        <LoaderCircle
          v-else-if="provider.status === 'checking'"
          :size="15"
          class="spin"
        />
        <CircleDashed v-else :size="15" />
        {{ statusLabel(provider.status) }}
      </div>

      <div class="provider-actions">
        <button
          class="button button-ghost button-small"
          @click="emit('test', provider)"
          :disabled="provider.status === 'checking'"
        >
          Test
        </button>
        <button
          class="button button-primary button-small"
          @click="emit('select', provider)"
        >
          {{ active ? 'Selected' : 'Use provider' }}
        </button>
      </div>
    </div>
  </article>
</template>
ProviderForm.vue