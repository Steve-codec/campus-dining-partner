import { computed, shallowRef } from 'vue'
import { request } from '../api'
import type { Canteen, Stall, TasteTag } from '../types'

const canteens = shallowRef<Canteen[]>([])
const stalls = shallowRef<Stall[]>([])
const tags = shallowRef<TasteTag[]>([])
const tagNames = computed(() => new Map(tags.value.map((tag) => [tag.tag_id, tag.tag_name])))
const canteenNames = computed(() => new Map(canteens.value.map((canteen) => [canteen.canteen_id, canteen.canteen_name])))
let loading: Promise<void> | undefined

async function fetchCatalog() {
  const [canteenList, stallList, tasteTags] = await Promise.all([
    request<Canteen[]>('/canteens'),
    request<Stall[]>('/stalls'),
    request<TasteTag[]>('/taste-tags'),
  ])
  canteens.value = canteenList
  stalls.value = stallList
  tags.value = tasteTags
}

function loadCatalog() {
  loading ??= fetchCatalog().catch((error: unknown) => {
    loading = undefined
    throw error
  })
  return loading
}

export function useCatalog() {
  return { canteens, stalls, tags, tagNames, canteenNames, loadCatalog }
}
