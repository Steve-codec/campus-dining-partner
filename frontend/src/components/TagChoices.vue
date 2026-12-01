<script setup lang="ts">
import type { TasteTag } from '../types'

defineProps<{ tags: readonly TasteTag[]; label: string }>()
const selected = defineModel<number[]>({ required: true })
</script>

<template>
  <fieldset class="tag-fieldset">
    <legend>{{ label }}</legend>
    <div class="tag-choices">
      <label v-for="tag in tags" :key="tag.tag_id" class="tag-choice">
        <input v-model="selected" type="checkbox" :value="tag.tag_id" />
        <span>{{ tag.tag_name }}</span>
      </label>
    </div>
  </fieldset>
</template>
