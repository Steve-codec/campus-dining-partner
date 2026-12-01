<script setup lang="ts">
import { CalendarPlus, ClipboardList, Plus, UsersRound } from '@lucide/vue'
import { computed, shallowRef } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import EventCard from '../components/EventCard.vue'
import { useApiQuery } from '../composables/useApiQuery'
import { useCatalog } from '../composables/useCatalog'
import type { DiningEvent } from '../types'

const route = useRoute()
const tab = shallowRef<'hosted-events' | 'registrations'>('hosted-events')
const hosted = computed(() => tab.value === 'hosted-events')
const { data: events, pending, error, reload } = useApiQuery<DiningEvent[]>(() => `/me/${tab.value}`, [])
const { loadCatalog } = useCatalog()
void loadCatalog().catch(() => {
  // The records remain available when the tag dictionary cannot be loaded.
})
</script>

<template>
  <div class="content-width page-section">
    <div class="section-top">
      <div class="page-heading">
        <span class="page-icon"><UsersRound :size="24" aria-hidden="true" /></span>
        <div><h1>我的饭局</h1><p>查看发起的饭局，以及报名和退出记录。</p></div>
      </div>
      <RouterLink to="/events/new" class="button button-primary"><Plus :size="17" aria-hidden="true" />发起饭局</RouterLink>
    </div>
    <p v-if="route.query.deleted" class="notice notice-success" role="status">饭局已删除。</p>

    <section aria-label="个人饭局记录">
      <div class="switcher record-switch" aria-label="记录类型">
        <button type="button" :class="{ selected: hosted }" :aria-pressed="hosted" @click="tab = 'hosted-events'">
          <CalendarPlus :size="16" aria-hidden="true" />我发起的
        </button>
        <button type="button" :class="{ selected: !hosted }" :aria-pressed="!hosted" @click="tab = 'registrations'">
          <ClipboardList :size="16" aria-hidden="true" />我的报名
        </button>
      </div>
      <p v-if="pending" class="notice" role="status">正在加载饭局记录…</p>
      <div v-else-if="error" class="notice notice-error inline-notice" role="alert">
        {{ error }} <button type="button" class="button button-quiet" @click="reload">重试</button>
      </div>
      <div v-else-if="!events.length" class="panel empty-state">
        <ClipboardList :size="28" aria-hidden="true" />
        <h2>{{ hosted ? '还没有发起过饭局' : '还没有报名记录' }}</h2>
        <RouterLink :to="hosted ? '/events/new' : '/events'" class="button button-outline">
          {{ hosted ? '发起第一场饭局' : '去饭局广场' }}
        </RouterLink>
      </div>
      <div v-else class="event-grid">
        <EventCard v-for="event in events" :key="event.event_id" :event="event" :show-registration="!hosted" />
      </div>
    </section>
  </div>
</template>

<style scoped>
.record-switch { margin-bottom: 20px; }
.notice { margin-bottom: 18px; }
</style>
