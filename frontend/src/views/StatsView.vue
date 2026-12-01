<script setup lang="ts">
import { CalendarPlus, ChartNoAxesCombined, Grid2X2, UsersRound } from '@lucide/vue'
import { computed, shallowRef } from 'vue'
import { errorMessage } from '../api'
import HeatmapGrid from '../components/HeatmapGrid.vue'
import { useApiQuery } from '../composables/useApiQuery'
import { useCatalog } from '../composables/useCatalog'
import type { HeatmapCell, PersonalStats } from '../types'

const { canteens, canteenNames, loadCatalog } = useCatalog()
const canteenId = shallowRef('')
const catalogError = shallowRef('')
const label = computed(() => canteenNames.value.get(Number(canteenId.value)) ?? '全校')
const stats = useApiQuery<PersonalStats | null>('/me/stats', null)
const heatmap = useApiQuery<HeatmapCell[]>(() => canteenId.value ? `/heatmap?canteen_id=${canteenId.value}` : '/heatmap', [])
const total = computed(() => heatmap.data.value.reduce((sum, cell) => sum + cell.event_count, 0))
const { data: myStats, pending: statsPending, error: statsError } = stats
const { data: cells, pending: mapPending, error: mapError } = heatmap

async function fetchCatalog() {
  catalogError.value = ''
  try {
    await loadCatalog()
  } catch (failure) {
    catalogError.value = errorMessage(failure)
  }
}
void fetchCatalog()
</script>

<template>
  <div class="content-width page-section">
    <div class="page-heading">
      <span class="page-icon"><ChartNoAxesCombined :size="24" aria-hidden="true" /></span>
      <div><h1>饭点统计</h1><p>查看个人饭局次数和校园食堂的热门饭点。</p></div>
    </div>

    <section class="my-stats" aria-labelledby="my-stats-title">
      <h2 id="my-stats-title">个人统计</h2>
      <p v-if="statsPending" class="notice" role="status">正在加载个人统计…</p>
      <div v-else-if="statsError" class="notice notice-error inline-notice" role="alert">
        {{ statsError }} <button type="button" class="button button-quiet" @click="stats.reload">重试</button>
      </div>
      <dl v-else-if="myStats" class="stat-cards">
        <div class="panel stat-card">
          <dt><CalendarPlus :size="19" aria-hidden="true" />发起次数</dt>
          <dd><span data-testid="initiated-count">{{ myStats.initiated_count }}</span> <small>场</small></dd>
        </div>
        <div class="panel stat-card">
          <dt><UsersRound :size="19" aria-hidden="true" />参与次数</dt>
          <dd><span data-testid="participated-count">{{ myStats.participated_count }}</span> <small>场</small></dd>
        </div>
      </dl>
    </section>

    <section class="panel heatmap-panel" aria-labelledby="heatmap-title">
      <div class="section-top">
        <div>
          <h2 id="heatmap-title"><Grid2X2 :size="20" aria-hidden="true" />饭点热力图</h2>
          <p class="muted heatmap-description">按北京时间统计未取消饭局的星期和计划就餐小时。</p>
        </div>
        <label class="field canteen-select">食堂
          <select v-model="canteenId" name="canteen_id">
            <option value="">全部食堂</option>
            <option v-for="canteen in canteens" :key="canteen.canteen_id" :value="String(canteen.canteen_id)">{{ canteen.canteen_name }}</option>
          </select>
        </label>
      </div>
      <div v-if="catalogError" class="notice notice-error inline-notice" role="alert">
        {{ catalogError }} <button type="button" class="button button-quiet" @click="fetchCatalog">重新载入食堂</button>
      </div>
      <p v-if="mapPending" class="notice" role="status">正在加载热力图…</p>
      <div v-else-if="mapError" class="notice notice-error inline-notice" role="alert">
        {{ mapError }} <button type="button" class="button button-quiet" @click="heatmap.reload">重试</button>
      </div>
      <template v-else>
        <p class="heatmap-total" role="status">{{ label }}共 {{ total }} 场饭局</p>
        <HeatmapGrid :cells="cells" :label="label" />
      </template>
    </section>
  </div>
</template>

<style scoped>
.my-stats { margin-bottom: 25px; }
.my-stats h2 { margin: 0 0 12px; }
.stat-cards { display: grid; grid-template-columns: 1fr 1fr; gap: 15px; margin: 0; }
.stat-card { padding: clamp(16px, 4vw, 25px); }
.stat-card dt, .heatmap-panel h2 { display: flex; align-items: center; gap: 8px; }
.stat-card dt { color: var(--muted); }
.stat-card dt svg, .heatmap-panel h2 svg { color: var(--accent); }
.stat-card dd { font-size: 2.25rem; line-height: 1.1; font-weight: 800; margin: 9px 0 0; }
.stat-card small { font-size: 1rem; color: var(--muted); }
.heatmap-panel { padding: clamp(16px, 4vw, 28px); }
.heatmap-panel h2 { margin: 0 0 4px; }
.heatmap-description { margin: 0; }
.heatmap-total { color: var(--accent); font-size: .91rem; font-weight: 700; margin: 0 0 10px; }
.canteen-select { min-width: min(100%, 170px); }
</style>
