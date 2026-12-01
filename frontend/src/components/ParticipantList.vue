<script setup lang="ts">
import { UsersRound } from '@lucide/vue'
import { useApiQuery } from '../composables/useApiQuery'
import { actionTime } from '../format'
import type { Participant } from '../types'

const { eventId } = defineProps<{ eventId: number }>()
const { data, pending, error, reload } = useApiQuery<Participant[]>(() => `/events/${eventId}/participants`, [])
</script>

<template>
  <section class="panel detail-panel" aria-labelledby="participant-title">
    <h2 id="participant-title"><UsersRound :size="19" aria-hidden="true" />报名名单</h2>
    <p v-if="pending" class="notice" role="status">正在加载报名名单…</p>
    <div v-else-if="error" class="notice notice-error inline-notice" role="alert">
      {{ error }} <button type="button" class="button button-quiet" @click="reload">重试</button>
    </div>
    <p v-else-if="!data.length" class="muted">暂无已报名成员。</p>
    <ul v-else class="participants">
      <li v-for="participant in data" :key="participant.user_id" class="participant">
        <span class="participant-avatar" aria-hidden="true">{{ Array.from(participant.nickname)[0] }}</span>
        <span class="participant-name">
          <strong>{{ participant.nickname }}</strong>
          <span v-if="participant.is_host" class="tag tag-slot">发起人</span>
        </span>
        <time :datetime="participant.last_joined_at">{{ actionTime(participant.last_joined_at) }}</time>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.participants { list-style: none; padding: 0; margin: 0; }
.participant { display: flex; align-items: center; flex-wrap: wrap; gap: 10px 12px; padding: 12px 0; border-top: 1px solid var(--line); }
.participant-avatar { display: grid; place-items: center; background: var(--accent-wash); color: var(--accent); border-radius: 50%; width: 34px; height: 34px; flex: 0 0 34px; }
.participant-name { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; overflow-wrap: anywhere; }
.participant time { margin-left: auto; color: var(--muted); font-size: .82rem; }
</style>
