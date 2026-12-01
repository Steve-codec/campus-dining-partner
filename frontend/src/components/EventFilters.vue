<script setup lang="ts">
import { Filter, RotateCcw } from '@lucide/vue'
import { computed, reactive, watch } from 'vue'
import { useCatalog } from '../composables/useCatalog'
import { eventStatuses, mealSlots } from '../format'
import DateField from './DateField.vue'
import TagChoices from './TagChoices.vue'

const emit = defineEmits<{ apply: [query: string] }>()
const { canteens, stalls, tags } = useCatalog()
const defaults = () => ({
  canteen_id: '',
  stall_id: '',
  meal_date: '',
  meal_slot: '',
  event_status: 'UPCOMING',
  tag_ids: [] as number[],
})
const draft = reactive(defaults())
const visibleStalls = computed(() => draft.canteen_id
  ? stalls.value.filter((stall) => String(stall.canteen_id) === draft.canteen_id)
  : stalls.value)

watch(() => draft.canteen_id, () => {
  if (!visibleStalls.value.some((stall) => String(stall.stall_id) === draft.stall_id)) {
    draft.stall_id = ''
  }
})

function apply() {
  const { tag_ids, ...fields } = draft
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(fields)) {
    if (value) params.set(key, value)
  }
  for (const id of tag_ids) params.append('tag_id', String(id))
  emit('apply', params.toString())
}

function reset() {
  Object.assign(draft, defaults())
  apply()
}
</script>

<template>
  <form class="panel filter-panel" aria-label="筛选饭局" @submit.prevent="apply">
    <div class="filter-fields">
      <label class="field">食堂
        <select v-model="draft.canteen_id">
          <option value="">全部食堂</option>
          <option v-for="canteen in canteens" :key="canteen.canteen_id" :value="String(canteen.canteen_id)">{{ canteen.canteen_name }}</option>
        </select>
      </label>
      <label class="field">档口
        <select v-model="draft.stall_id">
          <option value="">全部档口</option>
          <option v-for="stall in visibleStalls" :key="stall.stall_id" :value="String(stall.stall_id)">{{ stall.stall_name }}</option>
        </select>
      </label>
      <DateField v-model="draft.meal_date" label="日期" />
      <label class="field">餐段
        <select v-model="draft.meal_slot">
          <option value="">全部餐段</option>
          <option v-for="(label, value) in mealSlots" :key="value" :value="value">{{ label }}</option>
        </select>
      </label>
      <label class="field">状态
        <select v-model="draft.event_status">
          <option v-for="(label, value) in eventStatuses" :key="value" :value="value">{{ label }}</option>
        </select>
      </label>
    </div>
    <div class="filter-bottom">
      <TagChoices v-model="draft.tag_ids" :tags="tags" label="口味标签（任选其一命中）" />
      <div class="button-group">
        <button type="button" class="button button-quiet" @click="reset"><RotateCcw :size="16" aria-hidden="true" />重置</button>
        <button type="submit" class="button button-primary"><Filter :size="16" aria-hidden="true" />筛选</button>
      </div>
    </div>
  </form>
</template>

<style scoped>
.filter-panel { padding: 20px; margin-bottom: 24px; }
.filter-fields { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 14px; }
.filter-bottom { display: flex; justify-content: space-between; align-items: end; flex-wrap: wrap; gap: 16px; margin-top: 17px; }
@media (max-width: 850px) { .filter-fields { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
@media (max-width: 540px) { .filter-fields { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
