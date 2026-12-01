<script setup lang="ts">
import { ArrowLeft, ArrowRight, CalendarPlus } from '@lucide/vue'
import { computed, reactive, shallowRef } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { ApiError, errorMessage, request } from '../api'
import DateField from '../components/DateField.vue'
import TagChoices from '../components/TagChoices.vue'
import { useCatalog } from '../composables/useCatalog'
import { useSession } from '../composables/useSession'
import { beijingMealTime, inputMealTime } from '../format'
import type { DiningEvent, EventInput } from '../types'

const { id } = defineProps<{ id?: string }>()
const { user } = useSession()
const router = useRouter()
const { canteens, stalls, tags, loadCatalog } = useCatalog()
const initialLoading = shallowRef(true)
const working = shallowRef(false)
const error = shallowRef('')
const unavailable = shallowRef('')
let originalMealTime: string | undefined
const form = reactive({
  title: '',
  canteenId: '',
  stallId: '',
  mealTime: '',
  capacity: 4 as number | '',
  description: '',
  tagIds: [] as number[],
})
const availableStalls = computed(() => stalls.value.filter((stall) => String(stall.canteen_id) === form.canteenId))
const back = computed(() => id ? { name: 'event-detail', params: { id } } : { name: 'events' })

async function load() {
  initialLoading.value = true
  unavailable.value = ''
  try {
    if (!id) {
      await loadCatalog()
      return
    }
    const [, event] = await Promise.all([loadCatalog(), request<DiningEvent>(`/events/${id}`)])
    if (event.host_user_id !== user.value?.user_id) {
      unavailable.value = '只有发起人可以编辑此饭局。'
      return
    }
    if (event.event_status !== 'UPCOMING') {
      unavailable.value = '只有未开始的饭局可以编辑。'
      return
    }
    originalMealTime = event.meal_time
    Object.assign(form, {
      title: event.title,
      canteenId: String(event.canteen_id),
      stallId: String(event.stall_id),
      mealTime: inputMealTime(event.meal_time),
      capacity: event.capacity,
      description: event.description ?? '',
      tagIds: [...event.tag_ids],
    })
  } catch (failure) {
    unavailable.value = failure instanceof ApiError && failure.status === 404 ? '饭局不存在' : errorMessage(failure)
  } finally {
    initialLoading.value = false
  }
}
void load()

async function submit() {
  error.value = ''
  if (!form.title.trim()) {
    error.value = '请填写饭局标题。'
    return
  }

  const body: EventInput = {
    title: form.title.trim(),
    stall_id: Number(form.stallId),
    meal_time: beijingMealTime(form.mealTime, originalMealTime),
    capacity: Number(form.capacity),
    description: form.description.trim() || null,
    tag_ids: form.tagIds,
  }
  working.value = true
  try {
    const event = await request<DiningEvent>(id ? `/events/${id}` : '/events', { method: id ? 'PUT' : 'POST', body })
    await router.push({ name: 'event-detail', params: { id: event.event_id }, query: { saved: id ? 'edited' : 'created' } })
  } catch (failure) {
    error.value = errorMessage(failure)
  } finally {
    working.value = false
  }
}
</script>

<template>
  <div class="content-width page-section form-page">
    <RouterLink :to="back" class="back-link"><ArrowLeft :size="17" aria-hidden="true" />{{ id ? '返回饭局详情' : '饭局广场' }}</RouterLink>
    <div class="page-heading">
      <span class="page-icon"><CalendarPlus :size="23" aria-hidden="true" /></span>
      <div><h1>{{ id ? '编辑饭局' : '发起饭局' }}</h1><p>人数上限包含发起人。就餐时间使用北京时间。</p></div>
    </div>

    <p v-if="initialLoading" class="notice" role="status">正在加载饭局表单…</p>
    <div v-else-if="unavailable" class="notice notice-error inline-notice" role="alert">
      {{ unavailable }} <button type="button" class="button button-quiet" @click="load">重试</button>
    </div>
    <section v-else class="panel form-panel">
      <p v-if="error" class="notice notice-error" role="alert">{{ error }}</p>
      <form class="form-stack" @submit.prevent="submit">
        <label class="field">饭局标题
          <input v-model="form.title" name="title" maxlength="100" required />
        </label>
        <div class="form-row">
          <label class="field">食堂
            <select v-model="form.canteenId" name="canteen_id" required @change="form.stallId = ''">
              <option value="" disabled>请选择食堂</option>
              <option v-for="canteen in canteens" :key="canteen.canteen_id" :value="String(canteen.canteen_id)">{{ canteen.canteen_name }}</option>
            </select>
          </label>
          <label class="field">档口
            <select v-model="form.stallId" name="stall_id" :disabled="!form.canteenId" required>
              <option value="" disabled>请选择档口</option>
              <option v-for="stall in availableStalls" :key="stall.stall_id" :value="String(stall.stall_id)">{{ stall.stall_name }}</option>
            </select>
          </label>
        </div>
        <div class="form-row">
          <DateField v-model="form.mealTime" label="就餐时间" name="meal_time" with-time required />
          <label class="field">人数上限
            <input v-model.number="form.capacity" name="capacity" type="number" min="2" max="65535" step="1" required />
          </label>
        </div>
        <TagChoices v-model="form.tagIds" :tags="tags" label="口味标签（选填）" />
        <label class="field">饭局说明
          <textarea v-model="form.description" name="description" rows="4" maxlength="500" placeholder="例如：在档口右边的座位区碰面。" />
        </label>
        <div class="button-group">
          <button type="submit" class="button button-primary" :disabled="working">
            {{ id ? '保存修改' : '发布饭局' }} <ArrowRight :size="17" aria-hidden="true" />
          </button>
          <RouterLink :to="back" class="button button-quiet">返回</RouterLink>
        </div>
      </form>
    </section>
  </div>
</template>

<style scoped>
.form-page { max-width: 760px; }
.form-panel { padding: clamp(20px, 4vw, 34px); }
.form-panel .notice { margin-bottom: 18px; }
</style>
