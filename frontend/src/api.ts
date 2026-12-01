export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE'
  body?: object
  signal?: AbortSignal
}

interface ErrorResponse {
  error?: { code?: string; message?: string }
}

let csrf: Promise<string> | undefined
let onUnauthorized: () => void = () => {}

export function setUnauthorizedHandler(handler: () => void) {
  onUnauthorized = handler
}

export function clearCsrf() {
  csrf = undefined
}

function getCsrf() {
  csrf ??= request<{ csrf_token: string }>('/auth/csrf')
    .then(({ csrf_token }) => csrf_token)
    .catch((error: unknown) => {
      clearCsrf()
      throw error
    })
  return csrf
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, signal } = options
  const headers = new Headers({ Accept: 'application/json' })
  if (body !== undefined) headers.set('Content-Type', 'application/json')
  if (method !== 'GET') headers.set('X-CSRF-Token', await getCsrf())

  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
      credentials: 'same-origin',
    })
  } catch (error) {
    if (signal?.aborted) throw error
    throw new ApiError(0, 'NETWORK_ERROR', '暂时无法连接服务器，请重试。')
  }
  if (response.status === 204) return undefined as T

  const payload: unknown = await response.json().catch(() => undefined)
  if (!response.ok) {
    const { error } = (payload ?? {}) as ErrorResponse
    if (response.status === 401 && !path.startsWith('/auth/')) onUnauthorized()
    if (response.status === 403 && error?.code?.includes('CSRF')) clearCsrf()
    throw new ApiError(
      response.status,
      error?.code ?? 'REQUEST_FAILED',
      error?.message ?? '请求未完成，请稍后重试。',
    )
  }
  if (payload === undefined) {
    throw new ApiError(response.status, 'INVALID_RESPONSE', '服务器返回了无法读取的数据。')
  }
  return payload as T
}

export function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : '操作未完成，请稍后重试。'
}
