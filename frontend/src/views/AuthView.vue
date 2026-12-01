<script setup lang="ts">
import { ArrowRight, UtensilsCrossed } from '@lucide/vue'
import { computed, reactive, shallowRef } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { errorMessage } from '../api'
import { useSession } from '../composables/useSession'

const { mode } = defineProps<{ mode: 'login' | 'register' }>()
const route = useRoute()
const router = useRouter()
const session = useSession()
const form = reactive({
  username: typeof route.query.username === 'string' ? route.query.username : '',
  nickname: '',
  password: '',
})
const error = shallowRef('')
const pending = shallowRef(false)
const registering = computed(() => mode === 'register')
const redirect = computed(() => {
  const value = route.query.redirect
  return typeof value === 'string' && /^\/(?![\\/])/.test(value) ? value : '/events'
})

async function submit() {
  pending.value = true
  error.value = ''
  try {
    if (registering.value) {
      await session.register(form.username, form.nickname, form.password)
      await router.replace({ name: 'login', query: { username: form.username, registered: '1', redirect: redirect.value } })
    } else {
      await session.login(form.username, form.password)
      await router.replace(redirect.value)
    }
  } catch (failure) {
    error.value = errorMessage(failure)
  } finally {
    pending.value = false
  }
}
</script>

<template>
  <div class="auth-layout content-width">
    <section class="auth-photo" aria-label="校园食堂用餐">
      <div class="auth-photo-copy">
        <UtensilsCrossed :size="26" aria-hidden="true" />
        <p>一起吃饭吧。</p>
        <span>和同学约好时间，在食堂见面。</span>
      </div>
    </section>

    <section class="auth-panel panel">
      <h1>{{ registering ? '注册账号' : '登录' }}</h1>
      <p class="muted">{{ registering ? '创建账号，开始组局或报名。' : '登录后浏览饭局、报名和查看活动记录。' }}</p>
      <p v-if="route.query.expired" class="notice" role="status">登录已失效，请重新登录。</p>
      <p v-if="route.query.registered" class="notice notice-success" role="status">注册成功，请登录。</p>
      <p v-if="error" class="notice notice-error" role="alert">{{ error }}</p>

      <form class="form-stack" @submit.prevent="submit">
        <label class="field">用户名
          <input v-model="form.username" name="username" autocomplete="username" maxlength="32" required />
        </label>
        <label v-if="registering" class="field">昵称
          <input v-model="form.nickname" name="nickname" autocomplete="nickname" maxlength="32" required />
        </label>
        <label class="field">密码
          <input
            v-model="form.password"
            name="password"
            type="password"
            :autocomplete="registering ? 'new-password' : 'current-password'"
            required
          />
        </label>
        <button type="submit" class="button button-primary auth-submit" :disabled="pending">
          {{ registering ? '注册' : '登录' }}<ArrowRight :size="18" aria-hidden="true" />
        </button>
      </form>

      <p v-if="registering" class="auth-switch">已有账号？
        <RouterLink :to="{ name: 'login', query: { redirect } }">登录</RouterLink>
      </p>
      <p v-else class="auth-switch">第一次使用？
        <RouterLink :to="{ name: 'register', query: { redirect } }">注册账号</RouterLink>
      </p>
    </section>
  </div>
</template>

<style scoped>
.auth-layout { display: grid; grid-template-columns: 1.15fr 1fr; gap: 24px; align-items: stretch; margin: 54px auto; min-height: 490px; }
.auth-photo { background: linear-gradient(0deg, #0b261cee, #0b261c19 70%), var(--meal-photo) 68% center / cover, #173c30; border-radius: var(--radius-xl); color: #fffaf0; display: flex; align-items: end; overflow: hidden; }
.auth-photo-copy { padding: 40px; }
.auth-photo-copy p { font-size: clamp(1.9rem, 4vw, 3.3rem); font-weight: 800; line-height: 1.1; margin: 12px 0; }
.auth-photo-copy span { color: #dce8dd; }
.auth-panel { align-self: center; padding: clamp(24px, 5vw, 48px); }
.auth-panel h1 { margin: 0; }
.auth-panel .form-stack { margin-top: 24px; }
.auth-submit { justify-content: space-between; }
.auth-switch { margin: 21px 0 0; color: var(--muted); font-size: .92rem; }
.auth-switch a { color: var(--accent); font-weight: 700; }
@media (max-width: 740px) {
  .auth-layout { grid-template-columns: 1fr; gap: 14px; margin: 24px auto; }
  .auth-photo { min-height: 190px; }
  .auth-photo-copy { padding: 24px; }
}
</style>
