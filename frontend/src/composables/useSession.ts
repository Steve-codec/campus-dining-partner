import { readonly, shallowRef } from 'vue'
import { ApiError, clearCsrf, request, setUnauthorizedHandler } from '../api'
import type { User } from '../types'

const user = shallowRef<User | null>(null)
let initialized: Promise<void> | undefined

function clear() {
  clearCsrf()
  user.value = null
}

setUnauthorizedHandler(clear)

function initialize() {
  initialized ??= request<User>('/auth/me')
    .then((profile) => { user.value = profile })
    .catch(() => { user.value = null })
  return initialized
}

async function login(username: string, password: string) {
  user.value = await request<User>('/auth/login', {
    method: 'POST',
    body: { username, password },
  })
}

async function register(username: string, nickname: string, password: string) {
  await request<User>('/auth/register', {
    method: 'POST',
    body: { username, nickname, password },
  })
}

async function logout() {
  try {
    await request<void>('/auth/logout', { method: 'POST' })
  } catch (error) {
    if (!(error instanceof ApiError && error.status === 401)) throw error
  }
  clear()
}

export function useSession() {
  return { user: readonly(user), initialize, login, register, logout }
}
