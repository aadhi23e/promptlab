
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Plus, Server, ShieldCheck, RefreshCw } from 'lucide-vue-next'

import ProviderCard from '../components/providers/ProviderCard.vue'
import ProviderForm from '../components/providers/ProviderForm.vue'

import {
  getProviders,
  createProvider,
  updateProvider,
  deleteProvider,
  testProvider,
} from '../services/providers'

import type {
  ProviderConnection,
  ProviderDraft,
} from '../types/provider'

const providers = ref<ProviderConnection[]>([])

const selectedId = ref<string | null>(
  localStorage.getItem('promptlab-active-provider'),
)

const formOpen = ref(false)
const editingProvider = ref<ProviderConnection | null>(null)

const isLoading = ref(false)
const isSaving = ref(false)
const pageError = ref('')
const pageMessage = ref('')

const selectedProvider = computed(
  () => providers.value.find((item) => item.id === selectedId.value),
)

async function refresh() {
  isLoading.value = true
  pageError.value = ''

  try {
    providers.value = await getProviders()

    // Remove a saved selection if that connection no longer exists.
    if (
      selectedId.value &&
      !providers.value.some((item) => item.id === selectedId.value)
    ) {
      selectedId.value = null
      localStorage.removeItem('promptlab-active-provider')
    }
  } catch (error) {
    pageError.value =
      error instanceof Error
        ? error.message
        : 'Could not load provider connections.'
  } finally {
    isLoading.value = false
  }
}

onMounted(refresh)

function openCreate() {
  editingProvider.value = null
  formOpen.value = true
}

function openEdit(provider: ProviderConnection) {
  editingProvider.value = provider
  formOpen.value = true
}

async function save(draft: ProviderDraft) {
  if (isSaving.value) return

  isSaving.value = true
  pageError.value = ''
  pageMessage.value = ''

  try {
    if (editingProvider.value) {
      await updateProvider(editingProvider.value.id, draft)
      pageMessage.value = 'Provider connection updated.'
    } else {
      const created = await createProvider(draft)
      pageMessage.value = 'Provider connection created.'

      // Automatically select the first newly created connection.
      if (!selectedId.value) {
        select(created)
      }
    }

    formOpen.value = false
    editingProvider.value = null

    await refresh()
  } catch (error) {
    pageError.value =
      error instanceof Error
        ? error.message
        : 'Could not save provider connection.'
  } finally {
    isSaving.value = false
  }
}

async function remove(provider: ProviderConnection) {
  if (!window.confirm(`Delete "${provider.name}"?`)) return

  pageError.value = ''
  pageMessage.value = ''

  try {
    await deleteProvider(provider.id)

    if (selectedId.value === provider.id) {
      selectedId.value = null
      localStorage.removeItem('promptlab-active-provider')
    }

    pageMessage.value = 'Provider connection deleted.'
    await refresh()
  } catch (error) {
    pageError.value =
      error instanceof Error
        ? error.message
        : 'Could not delete provider connection.'
  }
}

function select(provider: ProviderConnection) {
  selectedId.value = provider.id
  localStorage.setItem('promptlab-active-provider', provider.id)
  pageMessage.value = `${provider.name} selected.`
  pageError.value = ''
}

async function testConnection(provider: ProviderConnection) {
  pageError.value = ''
  pageMessage.value = ''

  provider.status = 'checking'

  try {
    const result = await testProvider(provider.id)

    provider.status = result.success ? 'connected' : 'error'
    provider.availableModels = result.models ?? []

    if (result.success) {
      pageMessage.value = result.message || `${provider.name} is connected.`
    } else {
      pageError.value = result.message || 'Provider connection test failed.'
    }
  } catch (error) {
    provider.status = 'error'

    pageError.value =
      error instanceof Error
        ? error.message
        : 'Could not test provider connection.'
  }
}
</script>

<template>
  <div class="view-content">
    <section class="stats-grid">
      <div class="stat-card">
        <div class="stat-icon purple">
          <Server :size="19" />
        </div>

        <div>
          <span class="stat-label">TOTAL CONNECTIONS</span>
          <strong>{{ providers.length }}</strong>
        </div>
      </div>

      <div class="stat-card">
        <div class="stat-icon green">
          <ShieldCheck :size="19" />
        </div>

        <div>
          <span class="stat-label">ACTIVE SELECTION</span>
          <strong class="stat-text">
            {{ selectedProvider?.name || 'None' }}
          </strong>
        </div>
      </div>
    </section>

    <section class="section-header">
      <div>
        <h2>Your connections</h2>
        <p>Configure and manage your LLM providers.</p>
      </div>

      <button
        class="button button-primary"
        :disabled="isSaving"
        @click="openCreate"
      >
        <Plus :size="17" />
        Add provider
      </button>
    </section>

    <div v-if="pageError" class="error-message" role="alert">
      {{ pageError }}
    </div>

    <div v-if="pageMessage" class="success-message" role="status">
      {{ pageMessage }}
    </div>

    <div v-if="isLoading" class="empty-state">
      <RefreshCw :size="22" />
      <p>Loading provider connections...</p>
    </div>

    <div v-else-if="providers.length" class="provider-grid">
      <ProviderCard
        v-for="provider in providers"
        :key="provider.id"
        :provider="provider"
        :active="provider.id === selectedId"
        @edit="openEdit"
        @delete="remove"
        @test="testConnection"
        @select="select"
      />
    </div>

    <div v-else class="empty-state">
      <div class="empty-icon">
        <Server :size="26" />
      </div>

      <h3>No providers configured</h3>

      <p>
        Add Ollama, Gemini or another compatible provider to get started.
      </p>

      <button class="button button-primary" @click="openCreate">
        <Plus :size="17" />
        Add your first provider
      </button>
    </div>

    <div class="security-banner">
      <ShieldCheck :size="19" />

      <div>
        <strong>Your credentials, your control</strong>
        <p>
          API keys are sent to the backend for secure credential storage.
          They are not returned when connections are listed.
        </p>
      </div>
    </div>

    <ProviderForm
      :open="formOpen"
      :provider="editingProvider"
      @close="formOpen = false"
      @save="save"
    />
  </div>
</template>
