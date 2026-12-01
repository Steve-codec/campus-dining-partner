<script setup lang="ts">
import { computed } from 'vue'
import type { HeatmapCell } from '../types'

const { cells, label } = defineProps<{ cells: readonly HeatmapCell[]; label: string }>()
const weekdays = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
const hours = Array.from({ length: 24 }, (_, hour) => hour)

const matrix = computed(() => {
  const values = new Map(cells.map(({ weekday_no, hour_no, event_count }) => [weekday_no * 24 + hour_no, event_count]))
  const peak = Math.max(1, ...values.values())
  return weekdays.map((day, index) => {
    const weekday = index + 1
    return {
      day,
      weekday,
      hours: hours.map((hour) => {
        const count = values.get(weekday * 24 + hour) ?? 0
        return {
          hour,
          count,
          level: count ? Math.ceil(count / peak * 3) : 0,
          description: `${day} ${hour}:00–${hour}:59，${count} 场`,
        }
      }),
    }
  })
})
</script>

<template>
  <div class="heatmap-scroll" tabindex="0" :aria-label="`${label}的小时格子`">
    <table class="heatmap-table" :aria-label="`${label}饭点热力图`">
      <thead>
        <tr>
          <th scope="col">星期</th>
          <th v-for="hour in hours" :key="hour" scope="col">{{ String(hour).padStart(2, '0') }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in matrix" :key="row.weekday">
          <th scope="row">{{ row.day }}</th>
          <td
            v-for="item in row.hours"
            :key="item.hour"
            :class="'heat-level-' + item.level"
            :data-weekday="row.weekday"
            :data-hour="item.hour"
            :title="item.description"
          >{{ item.count }}</td>
        </tr>
      </tbody>
    </table>
  </div>
  <div class="heat-legend" aria-label="颜色由浅到深表示饭局由少到多">
    <span>少</span>
    <i v-for="level in 4" :key="level" :class="'heat-level-' + (level - 1)" aria-hidden="true" />
    <span>多</span>
  </div>
</template>

<style scoped>
.heatmap-scroll { overflow-x: auto; padding-bottom: 8px; }
.heatmap-table { border-spacing: 4px; table-layout: fixed; width: 100%; min-width: 790px; color: var(--ink); text-align: center; font-size: .78rem; font-variant-numeric: tabular-nums; }
.heatmap-table th { font-weight: 600; width: 29px; color: var(--muted); white-space: nowrap; }
.heatmap-table th:first-child { width: 43px; text-align: start; }
.heatmap-table td { padding: 6px 0; border-radius: 5px; cursor: default; }
.heat-level-0 { background: #f1f3ef; color: #647166; }
.heat-level-1 { background: #d9edc9; color: #24422e; }
.heat-level-2 { background: #91c58c; color: #102c20; }
.heat-level-3 { background: #31784e; color: white; }
.heat-legend { display: flex; align-items: center; justify-content: flex-end; gap: 5px; color: var(--muted); font-size: .79rem; margin-top: 8px; }
.heat-legend i { width: 14px; height: 14px; border-radius: 3px; }
</style>
