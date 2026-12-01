export type MealSlot = 'BREAKFAST' | 'LUNCH' | 'DINNER' | 'LATE_NIGHT'
export type EventStatus = 'UPCOMING' | 'STARTED' | 'CANCELLED'
export type RegistrationStatus = 'JOINED' | 'EXITED'

export interface User {
  user_id: number
  username: string
  nickname: string
}

export interface Canteen {
  canteen_id: number
  canteen_name: string
}

export interface Stall {
  stall_id: number
  canteen_id: number
  stall_name: string
}

export interface TasteTag {
  tag_id: number
  tag_name: string
}

export interface EventInput {
  title: string
  stall_id: number
  meal_time: string
  capacity: number
  description: string | null
  tag_ids: number[]
}

export interface DiningEvent extends EventInput {
  event_id: number
  host_user_id: number
  host_nickname: string
  stall_name: string
  canteen_id: number
  canteen_name: string
  event_status: EventStatus
  meal_slot: MealSlot
  joined_count: number
  remaining_capacity: number
  registration_status: RegistrationStatus | null
  last_joined_at: string | null
  last_exited_at: string | null
  has_review: boolean
  can_delete: boolean
}

export interface Participant {
  user_id: number
  nickname: string
  is_host: boolean
  last_joined_at: string
}

export interface Recommendation extends DiningEvent {
  match_score: number
}

export interface Preferences {
  preferred_slot: MealSlot | null
  tag_ids: number[]
}

export interface Favorite extends Stall {
  canteen_name: string
  favorited_at: string
}

export interface PersonalStats {
  initiated_count: number
  participated_count: number
}

export interface HeatmapCell {
  weekday_no: number
  hour_no: number
  event_count: number
}
