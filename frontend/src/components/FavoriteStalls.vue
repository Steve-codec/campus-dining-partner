<script setup lang="ts">
import { Bookmark, MapPin } from '@lucide/vue'
import { computed, shallowRef } from 'vue'
import { errorMessage, request } from '../api'
import { useApiQuery } from '../composables/useApiQuery'
import { useCatalog } from '../composables/useCatalog'
import type { Favorite, Stall } from '../types'

const { stalls, canteenNames } = useCatalog()
const { data: favorites, pending, error, reload } = useApiQuery<Favorite[]>('/me/favorites', [])
const workingOn = shallowRef<number | null>(null)
const actionError = shallowRef('')
const message = shallowRef('')
const favoriteIds = computed(() => new Set(favorites.value.map((stall) => stall.stall_id)))
const available = computed(() => stalls.value.filter((stall) => !favoriteIds.value.has(stall.stall_id)))

async function toggle(stall: Stall) {
  if (workingOn.value !== null) return
  workingOn.value = stall.stall_id
  message.value = ''
  actionError.value = ''
  const isFavorite = favoriteIds.value.has(stall.stall_id)
  try {
    const url = `/me/favorites/${stall.stall_id}`
    if (isFavorite) {
      await request<void>(url, { method: 'DELETE' })
      favorites.value = favorites.value.filter((item) => item.stall_id !== stall.stall_id)
    } else {
      const favorite = await request<Favorite>(url, { method: 'PUT' })
      favorites.value = [favorite, ...favorites.value]
    }
    message.value = isFavorite ? '已取消收藏。' : '档口已收藏。'
  } catch (failure) {
    actionError.value = errorMessage(failure)
  } finally {
    workingOn.value = null
  }
}
</script>

<template>
  <section class="panel preference-panel" aria-labelledby="favorites-title">
    <h2 id="favorites-title"><Bookmark :size="20" aria-hidden="true" />我的收藏</h2>
    <p class="muted">收藏常去的档口，在推荐中优先看到相关饭局。</p>
    <p v-if="message" class="notice notice-success" role="status">{{ message }}</p>
    <p v-if="actionError" class="notice notice-error" role="alert">{{ actionError }}</p>
    <p v-if="pending" class="notice" role="status">正在加载档口收藏…</p>
    <div v-else-if="error" class="notice notice-error inline-notice" role="alert">
      {{ error }} <button type="button" class="button button-quiet" @click="reload">重试</button>
    </div>
    <template v-else>
      <p v-if="!favorites.length" class="muted">你还没有收藏档口。</p>
      <ul v-else class="stall-list" aria-label="已收藏档口">
        <li v-for="stall in favorites" :key="stall.stall_id" class="stall-row">
          <div class="stall-meta"><strong>{{ stall.stall_name }}</strong><span>{{ stall.canteen_name }}</span></div>
          <button type="button" class="button button-outline" :aria-label="`取消收藏 ${stall.stall_name}`" :disabled="workingOn !== null" @click="toggle(stall)">
            <Bookmark :size="16" fill="currentColor" aria-hidden="true" />取消收藏
          </button>
        </li>
      </ul>

      <h3 class="stall-heading"><MapPin :size="18" aria-hidden="true" />发现档口</h3>
      <p v-if="!available.length" class="muted">暂无其他档口。</p>
      <ul v-else class="stall-list" aria-label="可收藏档口">
        <li v-for="stall in available" :key="stall.stall_id" class="stall-row">
          <div class="stall-meta"><strong>{{ stall.stall_name }}</strong><span>{{ canteenNames.get(stall.canteen_id) }}</span></div>
          <button type="button" class="button button-outline" :aria-label="`收藏 ${stall.stall_name}`" :disabled="workingOn !== null" @click="toggle(stall)">
            <Bookmark :size="16" aria-hidden="true" />收藏
          </button>
        </li>
      </ul>
    </template>
  </section>
</template>

<style scoped>
.preference-panel .notice { margin-bottom: 14px; }
.stall-list { list-style: none; margin: 0; padding: 0; }
.stall-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; border-top: 1px solid var(--line); padding: 11px 0; }
.stall-row:last-child { padding-bottom: 0; }
.stall-meta { display: grid; gap: 3px; overflow-wrap: anywhere; }
.stall-meta span { color: var(--muted); font-size: .83rem; }
.stall-row .button { flex-shrink: 0; }
.stall-heading { display: flex; gap: 7px; align-items: center; margin: 22px 0 12px; font-size: 1rem; }
</style>
