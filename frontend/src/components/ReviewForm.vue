<script setup lang="ts">
import { Star } from '@lucide/vue'
import { shallowRef } from 'vue'
import { errorMessage, request } from '../api'

const { eventId } = defineProps<{ eventId: number }>()
const emit = defineEmits<{ reviewed: [] }>()
const rating = shallowRef<number | null>(null)
const content = shallowRef('')
const pending = shallowRef(false)
const error = shallowRef('')

async function submit() {
  if (rating.value === null) {
    error.value = '请选择评分。'
    return
  }
  pending.value = true
  error.value = ''
  try {
    await request(`/events/${eventId}/reviews`, {
      method: 'POST',
      body: { rating: rating.value, content: content.value.trim() || null },
    })
    emit('reviewed')
  } catch (failure) {
    error.value = errorMessage(failure)
  } finally {
    pending.value = false
  }
}
</script>

<template>
  <section class="panel detail-panel" aria-labelledby="review-title">
    <h2 id="review-title"><Star :size="19" aria-hidden="true" />评价饭局</h2>
    <p v-if="error" class="notice notice-error" role="alert">{{ error }}</p>
    <form class="form-stack" @submit.prevent="submit">
      <fieldset class="tag-fieldset">
        <legend>评分</legend>
        <div class="tag-choices">
          <label v-for="value in 5" :key="value" class="tag-choice">
            <input v-model="rating" type="radio" name="rating" :value="value" required />
            <span>{{ value }} 星</span>
          </label>
        </div>
      </fieldset>
      <label class="field">评价内容
        <textarea v-model="content" name="content" rows="3" maxlength="500" placeholder="选填" />
      </label>
      <div class="button-group"><button type="submit" class="button button-primary" :disabled="pending">提交评价</button></div>
    </form>
  </section>
</template>
