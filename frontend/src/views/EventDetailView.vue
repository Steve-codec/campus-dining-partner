<script setup lang="ts">
import { ArrowLeft, CalendarDays, MapPin, Pencil, RefreshCw, Star, UsersRound } from '@lucide/vue'
import { computed, shallowRef } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { ApiError, errorMessage, request } from '../api'
import ParticipantList from '../components/ParticipantList.vue'
import ReviewForm from '../components/ReviewForm.vue'
import { useApiQuery } from '../composables/useApiQuery'
import { useCatalog } from '../composables/useCatalog'
import { useSession } from '../composables/useSession'
import { actionTime, eventCount, eventStatuses, mealDateTime, mealSlots, registrationStatuses } from '../format'
import type { DiningEvent } from '../types'

type Action = 'join' | 'leave' | 'cancel' | 'delete'
const { id } = defineProps<{ id: string }>()
const route = useRoute()
const router = useRouter()
const { user } = useSession()
const { tagNames, loadCatalog } = useCatalog()
const { data: event, pending, error, cause, reload } = useApiQuery<DiningEvent | null>(() => `/events/${id}`, null)
const working = shallowRef(false)
const actionError = shallowRef('')
const notice = shallowRef(route.query.saved === 'created' ? '饭局已发布。' : route.query.saved === 'edited' ? '修改已保存。' : '')
const confirmation = shallowRef<'cancel' | 'delete' | null>(null)
const missing = computed(() => cause.value instanceof ApiError && cause.value.status === 404)
const isHost = computed(() => Boolean(event.value && user.value?.user_id === event.value.host_user_id))
const isUpcoming = computed(() => event.value?.event_status === 'UPCOMING')
const isJoined = computed(() => event.value?.registration_status === 'JOINED')
const canReview = computed(() => event.value?.event_status === 'STARTED' && isJoined.value && !event.value.has_review)
const successMessages = { join: '报名成功。', leave: '已退出饭局。', cancel: '饭局已取消。' }

void loadCatalog().catch(() => {
  // The detail remains available when the tag dictionary cannot be loaded.
})

async function change(action: Action) {
  if (working.value) return
  working.value = true
  actionError.value = ''
  notice.value = ''
  confirmation.value = null
  try {
    if (action === 'delete') {
      await request(`/events/${id}`, { method: 'DELETE' })
      await router.replace({ name: 'records', query: { deleted: '1' } })
      return
    }
    event.value = await request<DiningEvent>(`/events/${id}/${action}`, { method: 'POST' })
    notice.value = successMessages[action]
  } catch (failure) {
    actionError.value = errorMessage(failure)
    reload()
  } finally {
    working.value = false
  }
}

function reviewed() {
  notice.value = '评价已提交。'
  reload()
}
</script>

<template>
  <div class="content-width page-section details">
    <RouterLink to="/events" class="back-link"><ArrowLeft :size="17" aria-hidden="true" />饭局广场</RouterLink>
    <p v-if="actionError && !error" class="notice notice-error" role="alert">{{ actionError }}</p>
    <p v-if="notice && !pending && event" class="notice notice-success" role="status">{{ notice }}</p>

    <p v-if="pending" class="notice" role="status">正在加载饭局详情…</p>
    <div v-else-if="missing" class="empty-state panel" role="alert">
      <h1>饭局不存在</h1>
      <RouterLink to="/events" class="button button-primary">返回饭局广场</RouterLink>
    </div>
    <div v-else-if="error" class="notice notice-error inline-notice" role="alert">
      {{ error }} <button type="button" class="button button-quiet" @click="reload">重试</button>
    </div>

    <template v-else-if="event">
      <div class="detail-layout">
        <div class="detail-primary">
          <section class="detail-hero panel" aria-labelledby="event-title">
            <div class="tag-list">
              <span class="tag tag-slot">{{ mealSlots[event.meal_slot] }}</span>
              <span data-testid="event-status" class="status-pill" :class="'status-' + event.event_status.toLowerCase()">
                {{ eventStatuses[event.event_status] }}
              </span>
              <span v-if="isUpcoming && event.remaining_capacity <= 0" class="tag tag-full">已满员</span>
            </div>
            <h1 id="event-title">{{ event.title }}</h1>
            <div class="detail-meta">
              <p><MapPin :size="19" aria-hidden="true" /><span>{{ event.canteen_name }} · {{ event.stall_name }}</span></p>
              <p><CalendarDays :size="19" aria-hidden="true" /><time :datetime="event.meal_time">{{ mealDateTime(event.meal_time) }}</time></p>
              <p><UsersRound :size="19" aria-hidden="true" /><span>{{ event.host_nickname }} 发起</span></p>
            </div>
            <div v-if="event.tag_ids.length && tagNames.size" class="tag-list" aria-label="口味标签">
              <span v-for="tagId in event.tag_ids" :key="tagId" class="tag">{{ tagNames.get(tagId) }}</span>
            </div>
          </section>

          <section v-if="event.description" class="panel detail-panel" aria-labelledby="description-title">
            <h2 id="description-title">饭局说明</h2>
            <p class="description">{{ event.description }}</p>
          </section>
          <ParticipantList v-if="isHost" :event-id="event.event_id" />
          <ReviewForm v-if="canReview" :event-id="event.event_id" @reviewed="reviewed" />
          <p v-else-if="event.has_review" class="notice notice-success"><Star :size="17" aria-hidden="true" />你已评价此饭局。</p>
        </div>

        <aside class="panel detail-panel booking-panel" aria-labelledby="booking-title">
          <div class="booking-top">
            <h2 id="booking-title">报名情况</h2>
            <button type="button" class="icon-button" aria-label="刷新饭局详情" title="刷新饭局详情" :disabled="working" @click="reload"><RefreshCw :size="17" aria-hidden="true" /></button>
          </div>
          <p class="booking-count" data-testid="event-count">{{ eventCount(event) }}</p>
          <progress class="booking-progress" :value="event.joined_count" :max="event.capacity" aria-label="报名人数占比" />
          <p class="muted booking-remaining">剩余 {{ event.remaining_capacity }} 个名额</p>

          <template v-if="event.registration_status">
            <p class="booking-registration">我的报名 <span class="tag" :class="{ 'tag-slot': isJoined }">{{ registrationStatuses[event.registration_status] }}</span></p>
            <dl class="booking-times">
              <div v-if="event.last_joined_at"><dt>最近报名</dt><dd><time :datetime="event.last_joined_at">{{ actionTime(event.last_joined_at) }}</time></dd></div>
              <div v-if="event.last_exited_at"><dt>最近退出</dt><dd><time :datetime="event.last_exited_at">{{ actionTime(event.last_exited_at) }}</time></dd></div>
            </dl>
          </template>

          <div v-if="isUpcoming" class="booking-actions">
            <template v-if="isHost">
              <RouterLink :to="{ name: 'event-edit', params: { id } }" class="button button-primary">
                <Pencil :size="17" aria-hidden="true" />编辑饭局
              </RouterLink>
              <div class="button-group">
                <button type="button" class="button button-outline" :disabled="working" @click="confirmation = 'cancel'">取消饭局</button>
                <button v-if="event.can_delete" type="button" class="button button-danger-quiet" :disabled="working" @click="confirmation = 'delete'">删除饭局</button>
              </div>
            </template>
            <button v-else-if="isJoined" type="button" class="button button-outline" :disabled="working" @click="change('leave')">退出饭局</button>
            <button v-else-if="event.remaining_capacity > 0" type="button" class="button button-primary" :disabled="working" @click="change('join')">
              {{ event.registration_status === 'EXITED' ? '重新报名' : '报名饭局' }}
            </button>
          </div>
          <div v-if="confirmation" class="confirm-box" role="group" :aria-label="confirmation === 'delete' ? '确认删除饭局' : '确认取消饭局'">
            <p>{{ confirmation === 'delete' ? '确定永久删除这场饭局？' : '确定取消这场饭局？报名记录将保留。' }}</p>
            <div class="button-group">
              <button type="button" class="button button-danger" @click="change(confirmation)">
                {{ confirmation === 'delete' ? '确认删除' : '确认取消' }}
              </button>
              <button type="button" class="button button-quiet" @click="confirmation = null">返回</button>
            </div>
          </div>
        </aside>
      </div>
    </template>
  </div>
</template>

<style scoped>
.details { max-width: 1040px; }
.details > .notice { margin-bottom: 16px; }
.detail-layout { display: grid; grid-template-columns: minmax(0, 1fr) minmax(285px, .48fr); gap: 20px; align-items: start; }
.detail-primary { display: grid; gap: 18px; }
.detail-hero { padding: clamp(22px, 4vw, 36px); background: linear-gradient(120deg, #f3f8ee, var(--surface) 78%); }
.detail-hero h1 { margin: 14px 0 20px; overflow-wrap: anywhere; }
.detail-meta { display: grid; gap: 8px; margin: 0 0 8px; color: var(--muted); }
.detail-meta p { margin: 0; display: flex; align-items: center; gap: 9px; }
.detail-meta svg { flex: 0 0 auto; color: var(--accent); }
.detail-hero > .tag-list:last-child { margin-top: 18px; }
.description { white-space: pre-wrap; overflow-wrap: anywhere; margin: 0; }
.booking-top { display: flex; align-items: center; justify-content: space-between; gap: 7px; }
.booking-top h2 { margin: 0; }
.booking-count { margin: 11px 0 4px; font-size: clamp(1.55rem, 3vw, 2.2rem); font-weight: 800; letter-spacing: -.045em; }
.booking-progress { width: 100%; height: 9px; appearance: none; border: 0; border-radius: 99px; overflow: hidden; color: var(--accent); background: var(--accent-wash); }
.booking-progress::-webkit-progress-bar { background: var(--accent-wash); }
.booking-progress::-webkit-progress-value { background: var(--accent); border-radius: 99px; }
.booking-progress::-moz-progress-bar { background: var(--accent); }
.booking-remaining { font-size: .88rem; margin: 8px 0 18px; }
.booking-registration { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin: 0; padding-top: 14px; border-top: 1px solid var(--line); font-size: .9rem; font-weight: 700; }
.booking-times { display: grid; gap: 8px; margin: 9px 0 0; font-size: .82rem; color: var(--muted); }
.booking-times div { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 4px 8px; }
.booking-times dd { margin: 0; }
.booking-actions { display: grid; gap: 10px; margin-top: 18px; }
.confirm-box { margin-top: 17px; border: 1px solid #efd0cc; background: #fff5f3; padding: 12px; border-radius: var(--radius); font-size: .9rem; }
.confirm-box p { margin: 0 0 10px; }
@media (max-width: 720px) { .detail-layout { grid-template-columns: 1fr; } }
</style>
