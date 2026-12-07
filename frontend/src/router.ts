
import { createRouter, createWebHistory } from 'vue-router'

import PlaygroundView from './views/PlaygroundView.vue'
import ProvidersView from './views/ProvidersView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      redirect: '/playground',
    },
    {
      path: '/playground',
      name: 'playground',
      component: PlaygroundView,
    },
    {
      path: '/providers',
      name: 'providers',
      component: ProvidersView,
    },
  ],
})

export default router
