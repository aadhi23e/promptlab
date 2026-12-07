
<script setup lang="ts">
import AppSidebar from './components/layout/AppSidebar.vue'
import AppHeader from './components/layout/AppHeader.vue'
</script>

<template>
  <div class="app-shell">
    <AppSidebar />

    <main class="main-area">
      <AppHeader />

      <div class="page-container">
        <RouterView />
      </div>
    </main>
  </div>
</template>
