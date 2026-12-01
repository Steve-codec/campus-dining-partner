<script setup lang="ts">
import { ArrowUpRight, CalendarDays, MapPin, Sparkles, UsersRound } from '@lucide/vue'
import { RouterLink } from 'vue-router'
import { useCatalog } from '../composables/useCatalog'
import { actionTime, eventCount, eventStatuses, mealDateTime, mealSlots, registrationStatuses } from '../format'
import type { DiningEvent } from '../types'

defineProps<{
  event: DiningEvent
  matchScore?: number
  showRegistration?: boolean
}>()

const { tagNames } = useCatalog()
</script>

<template>
  <article class="event-card panel">
    <div class="event-card-top">
      <span class="tag tag-slot">{{ mealSlots[event.meal_slot] }}</span>
      <span v-if="matchScore !== undefined" class="score">
        <Sparkles :size="15" aria-hidden="true" /> 匹配度 {{ matchScore }} 分
      </span>
      <span v-else class="status-pill" :class="'status-' + event.event_status.toLowerCase()">
        {{ eventStatuses[event.event_status] }}
      </span>
    </div>

    <h3>
      <RouterLink :to="{ name: 'event-detail', params: { id: event.event_id } }">
        {{ event.title }}
        <ArrowUpRight :size="18" aria-hidden="true" />
      </RouterLink>
    </h3>
    <div class="card-meta">
      <span><MapPin :size="16" aria-hidden="true" />{{ event.canteen_name }} · {{ event.stall_name }}</span>
      <span><CalendarDays :size="16" aria-hidden="true" /><time :datetime="event.meal_time">{{ mealDateTime(event.meal_time) }}</time></span>
    </div>
    <div v-if="event.tag_ids.length && tagNames.size" class="tag-list" aria-label="口味标签">
      <span v-for="id in event.tag_ids" :key="id" class="tag">{{ tagNames.get(id) }}</span>
    </div>

    <div class="event-card-footer">
      <span class="card-count"><UsersRound :size="16" aria-hidden="true" />{{ eventCount(event) }}</span>
      <span v-if="showRegistration && event.registration_status" class="tag">
        {{ registrationStatuses[event.registration_status] }}
      </span>
      <span v-else-if="event.event_status === 'UPCOMING' && event.remaining_capacity <= 0" class="tag tag-full">已满员</span>
      <span v-else>{{ event.host_nickname }} 发起</span>
    </div>
    <dl v-if="showRegistration && event.registration_status" class="card-times">
      <div v-if="event.last_joined_at"><dt>最近报名</dt><dd><time :datetime="event.last_joined_at">{{ actionTime(event.last_joined_at) }}</time></dd></div>
      <div v-if="event.last_exited_at"><dt>最近退出</dt><dd><time :datetime="event.last_exited_at">{{ actionTime(event.last_exited_at) }}</time></dd></div>
    </dl>
  </article>
</template>

<style scoped>
.event-card { display: flex; flex-direction: column; min-width: 0; padding: 22px; }
.event-card-top, .event-card-footer { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.event-card h3 { font-size: 1.13rem; margin: 16px 0 12px; }
.event-card h3 a { display: flex; justify-content: space-between; align-items: start; gap: 8px; overflow-wrap: anywhere; }
.event-card h3 a svg { flex: 0 0 auto; color: var(--accent); }
.event-card h3 a:hover { color: var(--accent); }
.card-meta { display: grid; gap: 8px; margin-bottom: 14px; color: var(--muted); font-size: .88rem; }
.card-meta > span, .card-count, .score { display: flex; align-items: center; gap: 7px; }
.card-meta svg { flex: 0 0 auto; }
.score { color: var(--accent); font-size: .82rem; font-weight: 700; }
.event-card-footer { border-top: 1px solid var(--line); padding-top: 14px; margin-top: auto; font-size: .82rem; color: var(--muted); }
.card-count { color: var(--ink); font-weight: 700; white-space: nowrap; }
.card-times { display: grid; gap: 5px; margin: 10px 0 0; font-size: .78rem; color: var(--muted); }
.card-times div { display: flex; flex-wrap: wrap; gap: 4px 8px; }
.card-times dd { margin: 0; }
.tag-list { margin-bottom: 14px; }
</style>
