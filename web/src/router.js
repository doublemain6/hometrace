import { createRouter, createWebHistory } from 'vue-router'
import { request } from './lib/api.js'
import { clearSession, session } from './lib/session.js'
import AuthView from './views/AuthView.vue'
import ShellLayout from './components/ShellLayout.vue'
import ItemsView from './views/ItemsView.vue'
import SpacesView from './views/SpacesView.vue'
import RegistrationView from './views/RegistrationView.vue'
import MapView from './views/MapView.vue'
import MovesView from './views/MovesView.vue'
import SearchView from './views/SearchView.vue'
import AiUsageView from './views/AiUsageView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: AuthView, meta: { public: true } },
    { path: '/', component: ShellLayout, children: [
      { path: '', redirect: '/items' },
      { path: 'items', component: ItemsView },
      { path: 'spaces', component: SpacesView },
      { path: 'map', component: MapView },
      { path: 'moves/:moveId?', component: MovesView },
      { path: 'search', component: SearchView },
      { path: 'ai-usage', component: AiUsageView },
      { path: 'registration/:jobId?', component: RegistrationView },
    ] },
    { path: '/:pathMatch(.*)*', redirect: '/items' },
  ],
})

router.beforeEach(async to => {
  if (session.token && !session.user) {
    try { session.user = await request('/auth/me') }
    catch { clearSession() }
  }
  if (!to.meta.public && !session.token) return { path: '/login', query: { next: to.fullPath } }
  if (to.path === '/login' && session.token) return '/items'
})

export default router
