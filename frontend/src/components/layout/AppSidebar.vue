
<script setup lang="ts">
import {
  FlaskConical,
  MessageSquare,
  Server,
  Settings,
  ChevronLeft,
} from 'lucide-vue-next'
import { useRoute, useRouter } from 'vue-router'

const route = useRoute()
const router = useRouter()

const navigate = (path: string) => router.push(path)
</script>

<template>
  <aside class="sidebar">
    <div class="brand">
      <div class="brand-icon">
        <FlaskConical :size="21" />
      </div>
      <div class="brand-copy">
        <span class="brand-name">PromptLab</span>
        <span class="brand-subtitle">LLM WORKBENCH</span>
      </div>
      <button class="icon-button collapse-button" title="Sidebar">
        <ChevronLeft :size="17" />
      </button>
    </div>

    <div class="workspace-label">WORKSPACE</div>

    <nav class="sidebar-nav">
      <button
        class="nav-item"
        :class="{ active: route.path === '/playground' }"
        @click="navigate('/playground')"
      >
        <MessageSquare :size="18" />
        <span>Playground</span>
      </button>

      <button
        class="nav-item"
        :class="{ active: route.path === '/providers' }"
        @click="navigate('/providers')"
      >
        <Server :size="18" />
        <span>Providers</span>
      </button>
    </nav>

    <div class="sidebar-bottom">
      <button class="nav-item" disabled title="Coming soon">
        <Settings :size="18" />
        <span>Settings</span>
        <span class="coming-soon">SOON</span>
      </button>

      <div class="sidebar-footer">
        <div class="footer-dot"></div>
        <div>
          <div class="footer-title">PromptLab</div>
          <div class="footer-version">v0.1.0 · PREVIEW</div>
        </div>
      </div>
    </div>
  </aside>
</template>
