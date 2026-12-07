
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { X, Eye, EyeOff } from 'lucide-vue-next'
import {
  providerPresets,
  type ProviderConnection,
  type ProviderDraft,
  type ProviderType,
} from '../../types/provider'

const props = defineProps<{
  open: boolean
  provider?: ProviderConnection | null
}>()

const emit = defineEmits<{
  close: []
  save: [draft: ProviderDraft]
}>()

const name = ref('')
const type = ref<ProviderType>('ollama')
const baseUrl = ref('')
const defaultModel = ref('')
const apiKey = ref('')
const timeoutSeconds = ref(120)
const showKey = ref(false)

const editing = computed(() => Boolean(props.provider))

watch(
  () => [props.open, props.provider] as const,
  ([open, provider]) => {
    if (!open) return

    if (provider) {
      name.value = provider.name
      type.value = provider.type
      baseUrl.value = provider.baseUrl
      defaultModel.value = provider.defaultModel
      apiKey.value = ''
      timeoutSeconds.value = provider.timeoutSeconds
    } else {
      applyPreset('ollama')
    }

    showKey.value = false
  },
  { immediate: true },
)

function applyPreset(value: ProviderType) {
  type.value = value
  const preset = providerPresets[value]

  name.value = preset.name
  baseUrl.value = preset.baseUrl
  defaultModel.value = preset.defaultModel
  apiKey.value = ''
}

function submit() {
  if (!name.value.trim() || !baseUrl.value.trim()) return

  emit('save', {
    name: name.value.trim(),
    type: type.value,
    baseUrl: baseUrl.value.trim(),
    defaultModel: defaultModel.value.trim(),
    apiKey: apiKey.value,
    timeoutSeconds: timeoutSeconds.value,
  })
}
</script>

<template>
  <div v-if="open" class="modal-backdrop" @click.self="emit('close')">
    <section class="modal">
      <div class="modal-header">
        <div>
          <h2>{{ editing ? 'Edit provider' : 'Add provider' }}</h2>
          <p>Configure a connection to your model provider.</p>
        </div>
        <button class="icon-button" @click="emit('close')">
          <X :size="19" />
        </button>
      </div>

      <form class="provider-form" @submit.prevent="submit">
        <label class="field">
          <span>Provider type</span>
          <select
            :value="type"
            @change="applyPreset(($event.target as HTMLSelectElement).value as ProviderType)"
          >
            <option value="ollama">Ollama (Local)</option>
            <option value="gemini">Google Gemini</option>
            <option value="openai-compatible">OpenAI-compatible API</option>
          </select>
        </label>

        <label class="field">
          <span>Connection name</span>
          <input
            v-model="name"
            placeholder="e.g. My local Ollama"
            required
          />
        </label>

        <label class="field">
          <span>Base URL</span>
          <input
            v-model="baseUrl"
            type="url"
            placeholder="http://localhost:11434/v1"
            required
          />
        </label>

        <label class="field">
          <span>Default model</span>
          <input
            v-model="defaultModel"
            placeholder="e.g. llama3.2:3b"
          />
        </label>

        <label class="field">
          <span>
            API key
            <small v-if="type === 'ollama'">Optional for local Ollama</small>
            <small v-else>Leave blank to keep the existing key</small>
          </span>
          <div class="password-input">
            <input
              v-model="apiKey"
              :type="showKey ? 'text' : 'password'"
              autocomplete="new-password"
              placeholder="Enter API key"
            />
            <button
              type="button"
              class="icon-button"
              @click="showKey = !showKey"
              :title="showKey ? 'Hide key' : 'Show key'"
            >
              <EyeOff v-if="showKey" :size="17" />
              <Eye v-else :size="17" />
            </button>
          </div>
        </label>

        <label class="field">
          <span>Request timeout (seconds)</span>
          <input
            v-model.number="timeoutSeconds"
            type="number"
            min="1"
            max="300"
            required
          />
        </label>

        <div class="form-note">
          <span>Security note</span>
          API keys are not saved by this frontend demo. Secure credential
          storage will be implemented by the backend.
        </div>

        <div class="modal-actions">
          <button
            type="button"
            class="button button-ghost"
            @click="emit('close')"
          >
            Cancel
          </button>
          <button type="submit" class="button button-primary">
            {{ editing ? 'Save changes' : 'Add provider' }}
          </button>
        </div>
      </form>
    </section>
  </div>
</template>
