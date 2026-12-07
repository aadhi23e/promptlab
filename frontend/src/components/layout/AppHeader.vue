
<script setup lang="ts">
import { useRoute } from 'vue-router'
import { FlaskConical, Server } from 'lucide-vue-next'

const route = useRoute()

const pageTitle = () =>
  route.path === '/providers' ? 'Providers' : 'Playground'

const pageDescription = () =>
  route.path === '/providers'
    ? 'Manage your model connections and configurations.'
    : 'Experiment with language models and generation settings.'
</script>

<template>
  <header class="topbar">
    <div class="breadcrumb">
      <FlaskConical :size="16" />
      <span>PromptLab</span>
      <span class="breadcrumb-separator">/</span>
      <Server v-if="route.path === '/providers'" :size="15" />
      <span class="breadcrumb-current">{{ pageTitle() }}</span>
    </div>

    <div class="topbar-right">
      <span class="environment-label">
        <span class="footer-dot"></span>
        Local workspace
      </span>
    </div>
  </header>

  <div class="page-heading">
    <div>
      <h1>{{ pageTitle() }}</h1>
      <p>{{ pageDescription() }}</p>
    </div>
  </div>
</template>
