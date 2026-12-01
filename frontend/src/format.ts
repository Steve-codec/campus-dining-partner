import type { DiningEvent, EventStatus, MealSlot, RegistrationStatus } from './types'

export const mealSlots: Record<MealSlot, string> = {
  BREAKFAST: '早餐',
  LUNCH: '午餐',
  DINNER: '晚餐',
  LATE_NIGHT: '夜宵',
}

export const eventStatuses: Record<EventStatus, string> = {
  UPCOMING: '未开始',
  STARTED: '已开始',
  CANCELLED: '已取消',
}

export const registrationStatuses: Record<RegistrationStatus, string> = {
  JOINED: '已报名',
  EXITED: '已退出',
}

export const dateTimeFormatter = new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'Asia/Shanghai',
  year: 'numeric',
  month: 'long',
  day: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})

export function mealDateTime(value: string) {
  return dateTimeFormatter.format(new Date(value))
}

export function eventCount(event: DiningEvent) {
  return `${event.joined_count} / ${event.capacity} 人`
}

export function inputMealTime(value: string) {
  return value.slice(0, 16)
}

export function beijingMealTime(value: string, original?: string) {
  if (original && value === inputMealTime(original)) return original
  return `${value}:00+08:00`
}

const timestampFormatter = new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'Asia/Shanghai',
  year: 'numeric',
  month: 'long',
  day: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hourCycle: 'h23',
})

export function actionTime(value: string) {
  return timestampFormatter.format(new Date(value))
}
