import { computed, shallowRef, toValue, watch, type MaybeRefOrGetter } from 'vue'
import { errorMessage, request } from '../api'

export function useApiQuery<T>(path: MaybeRefOrGetter<string | null>, initialValue: T) {
  const data = shallowRef(initialValue)
  const pending = shallowRef(true)
  const error = shallowRef('')
  const cause = shallowRef<unknown>(null)
  const revision = shallowRef(0)

  watch([computed(() => toValue(path)), revision], async ([url], previous, onCleanup) => {
    const controller = new AbortController()
    onCleanup(() => controller.abort())
    if (url !== previous?.[0]) data.value = initialValue
    pending.value = Boolean(url)
    error.value = ''
    cause.value = null
    if (!url) return

    try {
      const result = await request<T>(url, { signal: controller.signal })
      if (!controller.signal.aborted) data.value = result
    } catch (failure) {
      if (controller.signal.aborted) return
      cause.value = failure
      error.value = errorMessage(failure)
    } finally {
      if (!controller.signal.aborted) pending.value = false
    }
  }, { immediate: true })

  return {
    data,
    pending,
    error,
    cause,
    reload: () => { revision.value++ },
  }
}
