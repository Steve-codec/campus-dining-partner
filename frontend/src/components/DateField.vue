<script setup lang="ts">
import { CalendarDays } from '@lucide/vue'
import { computed, useId, useTemplateRef, watchPostEffect } from 'vue'

const { label, name, required, withTime } = defineProps<{
  label: string
  name?: string
  required?: boolean
  withTime?: boolean
}>()
const model = defineModel<string>({ required: true })
const id = useId()
const input = useTemplateRef<HTMLInputElement>('input')
const picker = useTemplateRef<HTMLInputElement>('picker')
const supportsPicker = typeof HTMLInputElement.prototype.showPicker === 'function'
const displayValue = computed({
  get: () => withTime ? model.value.replace('T', ' ') : model.value,
  set: (value: string) => { model.value = withTime ? value.replace(' ', 'T') : value },
})

watchPostEffect(() => {
  const value = model.value
  const hasTime = withTime
  if (!input.value || !picker.value) return

  picker.value.value = value
  const valid = value === '' || (value.length === (hasTime ? 16 : 10) && picker.value.value === value)
  const message = hasTime ? '请输入有效的就餐时间（年-月-日 时:分）。' : '请输入有效的日期（年-月-日）。'
  input.value.setCustomValidity(valid ? '' : message)
})

function openPicker() {
  try {
    picker.value?.showPicker()
  } catch {
    input.value?.focus()
  }
}

function applySelection(event: Event) {
  model.value = (event.target as HTMLInputElement).value
}
</script>

<template>
  <div class="field">
    <label :for="id">{{ label }}</label>
    <div class="date-control">
      <input
        :id="id"
        ref="input"
        v-model="displayValue"
        class="date-text"
        :class="{ 'date-text-with-picker': supportsPicker }"
        :name="name"
        :placeholder="withTime ? '年-月-日 时:分' : '年-月-日'"
        :required="required"
        type="text"
        autocomplete="off"
        spellcheck="false"
      />
      <input
        ref="picker"
        class="native-picker"
        :type="withTime ? 'datetime-local' : 'date'"
        tabindex="-1"
        aria-hidden="true"
        @input="applySelection"
      />
      <button
        v-if="supportsPicker"
        class="picker-button"
        type="button"
        :aria-label="withTime ? '打开日期和时间选择器' : '打开日期选择器'"
        @click="openPicker"
      >
        <CalendarDays :size="17" aria-hidden="true" />
      </button>
    </div>
  </div>
</template>

<style scoped>
.date-control { position: relative; }
.date-text-with-picker { padding-right: 42px; }
.native-picker { position: absolute; inset: 0; opacity: 0; pointer-events: none; }
.picker-button {
  position: absolute;
  inset: 3px 3px 3px auto;
  display: grid;
  width: 34px;
  place-items: center;
  border: 0;
  border-radius: 5px;
  background: transparent;
  color: var(--ink);
  cursor: pointer;
}
.picker-button:hover { background: var(--accent-wash); }
</style>
