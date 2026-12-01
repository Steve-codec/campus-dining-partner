<script setup lang="ts">
import { CalendarDays, ChartNoAxesCombined, LogOut, Plus, Settings2, UsersRound, UtensilsCrossed } from '@lucide/vue'
import { shallowRef, watch } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import { errorMessage } from './api'
import { useSession } from './composables/useSession'

const { user, logout } = useSession()
const route = useRoute()
const router = useRouter()
const leaving = shallowRef(false)
const logoutError = shallowRef('')
const links = [
  { to: '/events', label: '饭局广场', icon: CalendarDays },
  { to: '/me', label: '我的饭局', icon: UsersRound },
  { to: '/me/preferences', label: '偏好与收藏', icon: Settings2 },
  { to: '/stats', label: '饭点统计', icon: ChartNoAxesCombined },
]

watch(user, (value, previous) => {
  if (previous && !value && !route.meta.public && !leaving.value) {
    void router.replace({ name: 'login', query: { redirect: route.fullPath, expired: '1' } })
  }
})

function isCurrent(path: string) {
  return path === '/events' ? route.path.startsWith('/events') : route.path === path
}

async function signOut() {
  leaving.value = true
  logoutError.value = ''
  try {
    await logout()
    await router.replace({ name: 'login' })
  } catch (error) {
    logoutError.value = errorMessage(error)
  } finally {
    leaving.value = false
  }
}
</script>

<template>
  <a class="skip-link" href="#main-content">跳至主要内容</a>
  <header class="site-header">
    <div class="header-inner">
      <RouterLink to="/" class="brand">
        <span class="brand-mark"><UtensilsCrossed :size="20" aria-hidden="true" /></span>
        <span>校园饭搭子</span>
      </RouterLink>
      <template v-if="user">
        <nav class="site-nav" aria-label="主导航">
          <RouterLink
            v-for="link in links"
            :key="link.to"
            :to="link.to"
            :class="{ current: isCurrent(link.to) }"
            :aria-current="isCurrent(link.to) ? 'page' : undefined"
          >
            <component :is="link.icon" :size="17" aria-hidden="true" />
            {{ link.label }}
          </RouterLink>
        </nav>
        <div class="account">
          <span class="account-name" :title="user.nickname">{{ user.nickname }}</span>
          <button type="button" class="icon-button sign-out" aria-label="退出登录" title="退出登录" :disabled="leaving" @click="signOut">
            <LogOut :size="18" aria-hidden="true" />
          </button>
        </div>
      </template>
      <div v-else class="site-auth-nav">
        <RouterLink to="/login" class="button button-quiet">登录</RouterLink>
        <RouterLink to="/register" class="button button-outline"><Plus :size="16" aria-hidden="true" />注册</RouterLink>
      </div>
    </div>
  </header>

  <main id="main-content" class="site-main">
    <p v-if="logoutError" class="notice notice-error content-width" role="alert">{{ logoutError }}</p>
    <RouterView v-slot="{ Component, route: current }">
      <component :is="Component" :key="current.path" />
    </RouterView>
  </main>

  <footer v-if="user" class="site-footer">
    <div class="content-width footer-inner">
      <span><UtensilsCrossed :size="15" aria-hidden="true" /> 校园饭搭子</span>
      <span>饭局时间均为北京时间</span>
    </div>
  </footer>
</template>
