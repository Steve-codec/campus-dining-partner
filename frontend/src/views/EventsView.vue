<script setup lang="ts">
import { ArrowRight, CalendarDays, Plus, Search, Sparkles } from '@lucide/vue'
import { computed, shallowRef } from 'vue'
import { RouterLink } from 'vue-router'
import { errorMessage } from '../api'
import EventCard from '../components/EventCard.vue'
import EventFilters from '../components/EventFilters.vue'
import { useApiQuery } from '../composables/useApiQuery'
import { useCatalog } from '../composables/useCatalog'
import type { DiningEvent, Recommendation } from '../types'

const { loadCatalog } = useCatalog()
const catalogError = shallowRef('')
const tab = shallowRef<'all' | 'recommended'>('all')
const filters = shallowRef('event_status=UPCOMING')
const showAll = computed(() => tab.value === 'all')
const events = useApiQuery<DiningEvent[]>(() => `/events?${filters.value}`, [])
const recommendations = useApiQuery<Recommendation[]>(() => showAll.value ? null : '/recommendations', [])
const active = computed(() => showAll.value ? events : recommendations)
const visibleEvents = computed(() => active.value.data.value)
const pending = computed(() => active.value.pending.value)
const error = computed(() => active.value.error.value)

async function fetchCatalog() {
  catalogError.value = ''
  try {
    await loadCatalog()
  } catch (failure) {
    catalogError.value = errorMessage(failure)
  }
}
void fetchCatalog()

function applyFilters(query: string) {
  if (query === filters.value) events.reload()
  else filters.value = query
}

function score(event: DiningEvent | Recommendation) {
  return 'match_score' in event ? event.match_score : undefined
}
</script>

<template>
  <div class="content-width page-section discovery">
    <section class="discovery-hero" aria-labelledby="discovery-title">
      <div class="hero-copy">
        <div class="hero-label"><CalendarDays :size="16" aria-hidden="true" /> 饭局广场</div>
        <h1 id="discovery-title">今天，<br />找个饭搭子。</h1>
        <p>选个食堂，约个时间，和同学一起吃饭。</p>
        <RouterLink :to="{ name: 'event-new' }" class="button button-sun">
          <Plus :size="18" aria-hidden="true" /> 发起饭局
        </RouterLink>
      </div>
    </section>

    <section class="discovery-results" aria-labelledby="results-title">
      <div class="section-top">
        <h2 id="results-title">发现饭局</h2>
        <div class="switcher" aria-label="饭局视图">
          <button type="button" :class="{ selected: showAll }" :aria-pressed="showAll" @click="tab = 'all'">
            <CalendarDays :size="16" aria-hidden="true" />全部饭局
          </button>
          <button type="button" :class="{ selected: !showAll }" :aria-pressed="!showAll" @click="tab = 'recommended'">
            <Sparkles :size="16" aria-hidden="true" />为你推荐
          </button>
        </div>
      </div>

      <div v-if="catalogError" class="notice notice-error inline-notice" role="alert">
        {{ catalogError }}
        <button type="button" class="button button-quiet" @click="fetchCatalog">重新载入筛选选项</button>
      </div>

      <EventFilters v-show="showAll" @apply="applyFilters" />
      <div v-if="!showAll" class="recommendation-note">
        推荐根据口味、收藏档口和偏好餐段计算。
        <RouterLink :to="{ name: 'preferences' }">调整偏好 <ArrowRight :size="14" aria-hidden="true" /></RouterLink>
      </div>

      <p v-if="pending" class="notice" role="status">正在加载饭局…</p>
      <div v-else-if="error" class="notice notice-error inline-notice" role="alert">
        {{ error }}
        <button type="button" class="button button-quiet" @click="active.reload">重试</button>
      </div>
      <div v-else-if="!visibleEvents.length" class="empty-state panel">
        <component :is="showAll ? Search : Sparkles" :size="27" aria-hidden="true" />
        <h3>{{ showAll ? '没有符合条件的饭局' : '暂时没有可推荐的饭局' }}</h3>
        <p>{{ showAll ? '调整筛选条件，或发起一场新饭局。' : '浏览饭局广场，查看其他饭局。' }}</p>
      </div>
      <template v-else>
        <p class="result-count" role="status">共 {{ visibleEvents.length }} 场饭局</p>
        <div class="event-grid">
          <EventCard v-for="event in visibleEvents" :key="event.event_id" :event="event" :match-score="score(event)" />
        </div>
      </template>
    </section>
  </div>
</template>

<style scoped>
.discovery { padding-top: 30px; }
.discovery-hero {
  background: linear-gradient(90deg, #153b2d 6%, #153b2d 45%, #153b2dbd 55%, #153b2d12 84%), var(--meal-photo) right 51% / auto 122%, #153b2d;
  background-repeat: no-repeat;
  min-height: 338px;
  border-radius: var(--radius-xl);
  display: flex;
  align-items: center;
  color: #fdf9ed;
  overflow: hidden;
}
.hero-copy { padding: 34px clamp(25px, 6vw, 72px); }
.hero-label { display: flex; gap: 8px; align-items: center; color: #d5e5d9; font-size: .9rem; font-weight: 700; }
.hero-copy h1 { margin: 13px 0 12px; font-size: clamp(2.1rem, 5.2vw, 4.25rem); line-height: 1.08; letter-spacing: -.065em; }
.hero-copy p { margin: 0 0 24px; color: #e6eee7; }
.discovery-results { margin-top: 30px; }
.recommendation-note { display: flex; align-items: center; flex-wrap: wrap; gap: 9px; color: var(--muted); font-size: .91rem; margin-bottom: 20px; }
.recommendation-note a { display: inline-flex; align-items: center; gap: 5px; color: var(--accent); font-weight: 700; }
.result-count { margin: 0 0 13px; color: var(--muted); font-size: .88rem; }
@media (max-width: 650px) {
  .discovery { padding-top: 18px; }
  .discovery-hero {
    min-height: 270px;
    background: linear-gradient(90deg, #153b2d, #153b2df7 25%, #153b2dca 53%, #153b2d33), var(--meal-photo) 61% center / auto 112%, #153b2d;
  }
  .discovery-results { margin-top: 24px; }
}
</style>
