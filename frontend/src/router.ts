import { createRouter, createWebHistory } from 'vue-router'
import { useSession } from './composables/useSession'
import AuthView from './views/AuthView.vue'
import EventDetailView from './views/EventDetailView.vue'
import EventFormView from './views/EventFormView.vue'
import EventsView from './views/EventsView.vue'
import NotFoundView from './views/NotFoundView.vue'
import PreferencesView from './views/PreferencesView.vue'
import RecordsView from './views/RecordsView.vue'
import StatsView from './views/StatsView.vue'

export const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    { path: '/', redirect: '/events' },
    { path: '/login', name: 'login', component: AuthView, props: { mode: 'login' }, meta: { public: true, title: '登录' } },
    { path: '/register', name: 'register', component: AuthView, props: { mode: 'register' }, meta: { public: true, title: '注册' } },
    { path: '/events', name: 'events', component: EventsView, meta: { title: '饭局广场' } },
    { path: '/events/new', name: 'event-new', component: EventFormView, meta: { title: '发起饭局' } },
    { path: '/events/:id(\\d+)', name: 'event-detail', component: EventDetailView, props: true, meta: { title: '饭局详情' } },
    { path: '/events/:id(\\d+)/edit', name: 'event-edit', component: EventFormView, props: true, meta: { title: '编辑饭局' } },
    { path: '/me', name: 'records', component: RecordsView, meta: { title: '我的饭局' } },
    { path: '/me/preferences', name: 'preferences', component: PreferencesView, meta: { title: '偏好与收藏' } },
    { path: '/stats', name: 'stats', component: StatsView, meta: { title: '饭点统计' } },
    { path: '/:pathMatch(.*)*', component: NotFoundView, meta: { title: '页面不存在' } },
  ],
})

router.beforeEach(async (to) => {
  const { user, initialize } = useSession()
  await initialize()
  if (!user.value && !to.meta.public) return { name: 'login', query: { redirect: to.fullPath } }
  if (user.value && to.meta.public) return { name: 'events' }
  return true
})

router.afterEach((to) => {
  document.title = `${to.meta.title ?? '饭局广场'} · 校园饭搭子`
})
