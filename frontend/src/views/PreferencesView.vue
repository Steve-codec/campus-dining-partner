<script setup lang="ts">
import { Settings2, SlidersHorizontal } from '@lucide/vue'
import { reactive, shallowRef, watch } from 'vue'
import { errorMessage, request } from '../api'
import FavoriteStalls from '../components/FavoriteStalls.vue'
import TagChoices from '../components/TagChoices.vue'
import { useApiQuery } from '../composables/useApiQuery'
import { useCatalog } from '../composables/useCatalog'
import { mealSlots } from '../format'
import type { MealSlot, Preferences } from '../types'

const { tags, loadCatalog } = useCatalog()
const { data, pending, error, reload } = useApiQuery<Preferences | null>('/me/preferences', null)
const catalogPending = shallowRef(true)
const catalogError = shallowRef('')
const saving = shallowRef(false)
const saveError = shallowRef('')
const saved = shallowRef(false)
const form = reactive({ preferredSlot: '' as MealSlot | '', tagIds: [] as number[] })

watch(data, (preferences) => {
  if (!preferences) return
  form.preferredSlot = preferences.preferred_slot ?? ''
  form.tagIds = [...preferences.tag_ids]
})

async function fetchCatalog() {
  catalogPending.value = true
  catalogError.value = ''
  try {
    await loadCatalog()
  } catch (failure) {
    catalogError.value = errorMessage(failure)
  } finally {
    catalogPending.value = false
  }
}
void fetchCatalog()

async function save() {
  saving.value = true
  saveError.value = ''
  saved.value = false
  try {
    data.value = await request<Preferences>('/me/preferences', {
      method: 'PUT',
      body: { preferred_slot: form.preferredSlot || null, tag_ids: form.tagIds },
    })
    saved.value = true
  } catch (failure) {
    saveError.value = errorMessage(failure)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="content-width page-section">
    <div class="page-heading">
      <span class="page-icon"><Settings2 :size="24" aria-hidden="true" /></span>
      <div><h1>偏好与收藏</h1><p>保存常吃的口味、餐段和档口，让推荐更合你口味。</p></div>
    </div>

    <p v-if="catalogPending" class="notice" role="status">正在加载基础资料…</p>
    <div v-else-if="catalogError" class="notice notice-error inline-notice" role="alert">
      {{ catalogError }} <button type="button" class="button button-quiet" @click="fetchCatalog">重试</button>
    </div>
    <div v-else class="preferences-grid">
      <section class="panel preference-panel" aria-labelledby="preferences-title">
        <h2 id="preferences-title"><SlidersHorizontal :size="20" aria-hidden="true" />用餐偏好</h2>
        <p v-if="pending" class="notice" role="status">正在加载用餐偏好…</p>
        <div v-else-if="error" class="notice notice-error inline-notice" role="alert">
          {{ error }} <button type="button" class="button button-quiet" @click="reload">重试</button>
        </div>
        <template v-else>
          <p v-if="saved" class="notice notice-success" role="status">偏好已保存。</p>
          <p v-if="saveError" class="notice notice-error" role="alert">{{ saveError }}</p>
          <form class="form-stack" @submit.prevent="save" @change="saved = false">
            <label class="field">偏好餐段
              <select v-model="form.preferredSlot" name="preferred_slot">
                <option value="">无偏好</option>
                <option v-for="(label, value) in mealSlots" :key="value" :value="value">{{ label }}</option>
              </select>
            </label>
            <TagChoices v-model="form.tagIds" :tags="tags" label="口味偏好" />
            <div class="button-group"><button type="submit" class="button button-primary" :disabled="saving">保存偏好</button></div>
          </form>
        </template>
      </section>
      <FavoriteStalls />
    </div>
  </div>
</template>

<style scoped>
.preferences-grid { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); align-items: start; gap: 20px; }
.preference-panel .notice { margin-bottom: 14px; }
@media (max-width: 690px) { .preferences-grid { grid-template-columns: 1fr; } }
</style>
