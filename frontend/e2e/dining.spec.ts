import { randomUUID } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'

const password = 'Dining-e2e!7'
const firstCanteen = { canteen: '第一食堂', stall: '家常小炒' }
const secondCanteen = { canteen: '第二食堂', stall: '素食轻食' }
const thirdCanteen = { canteen: '第三食堂', stall: '夜宵砂锅' }

function beijingDateAfter(days: number) {
  const hourInMilliseconds = 3_600_000
  return new Date(Date.now() + (8 + days * 24) * hourInMilliseconds)
    .toISOString()
    .slice(0, 10)
}

function account(role: string) {
  const suffix = randomUUID().slice(0, 12)
  return { username: `e2e_${role}_${suffix}`, nickname: `${role}-${suffix}` }
}

async function login(page: Page, username: string) {
  await page.getByLabel('用户名').fill(username)
  await page.getByLabel('密码').fill(password)
  await page.getByRole('button', { name: '登录', exact: true }).click()
}

async function register(page: Page, user: ReturnType<typeof account>) {
  await page.goto('/register')
  await page.getByLabel('用户名').fill(user.username)
  await page.getByLabel('昵称').fill(user.nickname)
  await page.getByLabel('密码').fill(password)
  await page.getByRole('button', { name: '注册', exact: true }).click()
  await expect(page).toHaveURL(/\/login(?:\?|$)/)
  await expect(page.getByLabel('用户名')).toHaveValue(user.username)
  await login(page, user.username)
  await expect(page).toHaveURL(/\/events$/)
}

function navigate(page: Page, name: string) {
  return page.getByRole('navigation', { name: '主导航' }).getByRole('link', { name, exact: true }).click()
}

function select(page: Page, name: string) {
  return page.getByRole('combobox', { name, exact: true })
}

async function createEvent(page: Page, event: {
  title: string
  canteen: string
  stall: string
  mealTime: string
  capacity: number
  tags?: string[]
}) {
  await navigate(page, '饭局广场')
  await page.getByRole('link', { name: '发起饭局', exact: true }).click()
  await page.getByLabel('饭局标题').fill(event.title)
  await select(page, '食堂').selectOption({ label: event.canteen })
  await select(page, '档口').selectOption({ label: event.stall })
  const mealTime = page.getByLabel('就餐时间')
  await expect(mealTime).toHaveAttribute('placeholder', '年-月-日 时:分')
  await mealTime.fill(event.mealTime.replace('T', ' '))
  await page.getByLabel('人数上限').fill(String(event.capacity))
  await page.getByLabel('饭局说明').fill('浏览器回归用例')
  for (const tag of event.tags ?? []) {
    await page.getByRole('checkbox', { name: tag, exact: true }).check()
  }
  const posted = page.waitForRequest(request => request.url().endsWith('/api/events') && request.method() === 'POST')
  await page.getByRole('button', { name: '发布饭局' }).click()
  expect((await posted).postDataJSON().meal_time).toBe(event.mealTime + ':00+08:00')
  await expect(page).toHaveURL(/\/events\/\d+(?:\?|$)/)
  await expect(page.getByRole('heading', { name: event.title, exact: true })).toBeVisible()
  return new URL(page.url()).pathname
}

function eventLink(page: Page, title: string) {
  return page.getByRole('link', { name: title, exact: true })
}

function eventCard(page: Page, title: string) {
  return page.getByRole('article').filter({ has: eventLink(page, title) })
}

async function cancelEvent(page: Page) {
  await page.getByRole('button', { name: '取消饭局', exact: true }).click()
  await page.getByRole('button', { name: '确认取消', exact: true }).click()
  await expect(page.getByTestId('event-status')).toHaveText('已取消')
}

async function deleteEvent(page: Page) {
  await page.getByRole('button', { name: '删除饭局', exact: true }).click()
  await page.getByRole('button', { name: '确认删除', exact: true }).click()
  await expect(page).toHaveURL(/\/me(?:\?|$)/)
  await expect(page.getByRole('status').filter({ hasText: '饭局已删除' })).toBeVisible()
}

test('the host edits and cancels an event while a guest can join, leave and rejoin', async ({ page, browser, baseURL }) => {
  const host = account('host')
  const guest = account('guest')
  const date = beijingDateAfter(4)
  const originalTitle = `${host.nickname} 午餐`
  const title = `${originalTitle} · 更新`
  const description = '在档口旁会合'
  await register(page, host)
  const eventPath = await createEvent(page, {
    ...firstCanteen,
    title: originalTitle,
    mealTime: `${date}T12:10`,
    capacity: 2,
    tags: ['清淡', '素食'],
  })
  await expect(page.getByTestId('event-count')).toHaveText(/1\s*\/\s*2/)
  await navigate(page, '饭局广场')
  await expect(eventLink(page, originalTitle)).toBeVisible()
  await page.reload()
  await eventLink(page, originalTitle).click()
  const roster = page.getByRole('region', { name: '报名名单' })
  await expect(roster.getByText(host.nickname, { exact: true })).toBeVisible()
  await expect(roster.getByText('发起人', { exact: true })).toBeVisible()

  await page.getByRole('link', { name: '编辑饭局', exact: true }).click()
  await page.getByLabel('饭局标题').fill(title)
  await page.getByLabel('饭局说明').fill(description)
  await page.getByRole('button', { name: '保存修改' }).click()
  await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible()

  const guestContext = await browser.newContext({ baseURL })
  try {
    const guestPage = await guestContext.newPage()
    await register(guestPage, guest)
    await select(guestPage, '食堂').selectOption({ label: firstCanteen.canteen })
    await select(guestPage, '档口').selectOption({ label: firstCanteen.stall })
    await guestPage.getByLabel('日期', { exact: true }).fill(date)
    await select(guestPage, '餐段').selectOption({ label: '午餐' })
    const applyFilters = () => guestPage.getByRole('button', { name: '筛选', exact: true }).click()
    const mild = guestPage.getByRole('checkbox', { name: '清淡', exact: true })
    const vegetarian = guestPage.getByRole('checkbox', { name: '素食', exact: true })
    await guestPage.getByRole('checkbox', { name: '甜口', exact: true }).check()
    await mild.check()
    await vegetarian.check()
    await applyFilters()
    await expect(eventLink(guestPage, title)).toHaveCount(1)
    await mild.uncheck()
    await vegetarian.uncheck()
    await applyFilters()
    await expect(eventLink(guestPage, title)).toHaveCount(0)
    await mild.check()
    await applyFilters()
    await expect(eventLink(guestPage, title)).toHaveCount(1)
    await eventLink(guestPage, title).click()
    await expect(guestPage).toHaveURL(new URL(eventPath, page.url()).href)
    await expect(guestPage.getByText(description, { exact: true })).toBeVisible()
    await expect(guestPage.getByRole('heading', { name: '报名名单' })).toHaveCount(0)
    await expect(guestPage.getByRole('link', { name: '编辑饭局' })).toHaveCount(0)
    await expect(guestPage.getByRole('button', { name: '取消饭局' })).toHaveCount(0)

    await guestPage.getByRole('button', { name: '报名饭局', exact: true }).click()
    await expect(guestPage.getByTestId('event-count')).toHaveText(/2\s*\/\s*2/)
    await page.reload()
    await expect(roster.getByText(guest.nickname, { exact: true })).toBeVisible()

    await navigate(guestPage, '饭局广场')
    await expect(eventCard(guestPage, title)).toContainText('已满员')
    await eventLink(guestPage, title).click()
    await guestPage.getByRole('button', { name: '退出饭局', exact: true }).click()
    await expect(guestPage.getByTestId('event-count')).toHaveText(/1\s*\/\s*2/)
    await page.getByRole('button', { name: '刷新饭局详情', exact: true }).click()
    await expect(page.getByTestId('event-count')).toHaveText(/1\s*\/\s*2/)
    await expect(page.getByRole('button', { name: '删除饭局', exact: true })).toHaveCount(0)
    await navigate(guestPage, '我的饭局')
    await guestPage.getByRole('button', { name: '我的报名', exact: true }).click()
    await expect(eventCard(guestPage, title)).toContainText('已退出')

    await eventLink(guestPage, title).click()
    await guestPage.getByRole('button', { name: '重新报名', exact: true }).click()
    await expect(guestPage.getByTestId('event-count')).toHaveText(/2\s*\/\s*2/)
    await cancelEvent(page)

    await guestPage.goto(eventPath)
    await expect(guestPage.getByTestId('event-status')).toHaveText('已取消')
    await expect(guestPage.getByRole('button', { name: '退出饭局', exact: true })).toHaveCount(0)
    await navigate(guestPage, '饭局广场')
    await select(guestPage, '状态').selectOption({ label: '已取消' })
    await applyFilters()
    await expect(eventCard(guestPage, title)).toContainText('已取消')
    await navigate(guestPage, '我的饭局')
    await guestPage.getByRole('button', { name: '我的报名', exact: true }).click()
    await expect(eventCard(guestPage, title)).toContainText('已报名')
    await expect(eventCard(guestPage, title)).toContainText('已取消')
    await expect(eventCard(guestPage, title)).toContainText('最近退出')
  } finally {
    await guestContext.close()
  }
})

test('the recommendation score tracks saved tastes, meal period and favorite stall', async ({ page, browser, baseURL }) => {
  const host = account('recohost')
  const visitor = account('revisitor')
  const title = `${host.nickname} 推荐午餐`
  await register(page, host)
  await createEvent(page, {
    ...secondCanteen,
    title,
    mealTime: `${beijingDateAfter(2)}T11:30`,
    capacity: 3,
    tags: ['清淡', '素食'],
  })

  const visitorContext = await browser.newContext({ baseURL })
  try {
    const visitorPage = await visitorContext.newPage()
    await register(visitorPage, visitor)
    await navigate(visitorPage, '偏好与收藏')
    await select(visitorPage, '偏好餐段').selectOption({ label: '午餐' })
    await visitorPage.getByRole('checkbox', { name: '清淡', exact: true }).check()
    await visitorPage.getByRole('checkbox', { name: '素食', exact: true }).check()
    await visitorPage.getByRole('button', { name: '保存偏好', exact: true }).click()
    await expect(visitorPage.getByRole('status').filter({ hasText: '偏好已保存' })).toBeVisible()
    const favorite = visitorPage.getByRole('button', { name: `收藏 ${secondCanteen.stall}`, exact: true })
    const unfavorite = visitorPage.getByRole('button', { name: `取消收藏 ${secondCanteen.stall}`, exact: true })
    await favorite.click()
    await expect(unfavorite).toBeVisible()

    await visitorPage.reload()
    await expect(visitorPage.getByRole('checkbox', { name: '清淡', exact: true })).toBeChecked()
    await expect(visitorPage.getByRole('checkbox', { name: '素食', exact: true })).toBeChecked()
    await expect(unfavorite).toBeVisible()
    await navigate(visitorPage, '饭局广场')
    await visitorPage.getByRole('button', { name: '为你推荐', exact: true }).click()
    await expect(eventCard(visitorPage, title)).toContainText(/匹配度\s*9\s*分/)

    await navigate(visitorPage, '偏好与收藏')
    await unfavorite.click()
    await expect(favorite).toBeVisible()
    await navigate(visitorPage, '饭局广场')
    await visitorPage.getByRole('button', { name: '为你推荐', exact: true }).click()
    await expect(eventCard(visitorPage, title)).toContainText(/匹配度\s*7\s*分/)
  } finally {
    await visitorContext.close()
  }

  await deleteEvent(page)
})

test('the 168-slot heatmap counts an event only at its canteen and time until cancellation', async ({ page }) => {
  const host = account('heatmap')
  const date = beijingDateAfter(6)
  const weekday = new Date(`${date}T00:00:00Z`).getUTCDay() || 7
  const hour = 3
  const slot = page.locator(`[data-weekday="${weekday}"][data-hour="${hour}"]`)
  const allSlots = page.locator('[data-weekday][data-hour]')
  const canteen = select(page, '食堂')
  const openStats = () => navigate(page, '饭点统计')
  const chooseCanteen = async (label: string) => {
    await canteen.selectOption({ label })
    const heatmap = page.getByRole('table', { name: `${label}饭点热力图`, exact: true })
    await expect(heatmap.locator('[data-weekday][data-hour]')).toHaveCount(168)
  }

  await register(page, host)
  await openStats()
  await expect(allSlots).toHaveCount(168)
  await expect(page.getByTestId('initiated-count')).toHaveText('0')
  const schoolCount = Number(await slot.textContent())
  await chooseCanteen(thirdCanteen.canteen)
  const venueCount = Number(await slot.textContent())
  await chooseCanteen(firstCanteen.canteen)
  const otherCount = Number(await slot.textContent())

  const eventPath = await createEvent(page, {
    ...thirdCanteen,
    title: `${host.nickname} 夜宵`,
    mealTime: `${date}T03:05`,
    capacity: 3,
  })
  await openStats()
  await expect(allSlots).toHaveCount(168)
  await expect(page.getByTestId('initiated-count')).toHaveText('1')
  await expect(page.getByTestId('participated-count')).toHaveText('0')
  await expect(slot).toHaveText(String(schoolCount + 1))
  await chooseCanteen(thirdCanteen.canteen)
  await expect(slot).toHaveText(String(venueCount + 1))
  await chooseCanteen(firstCanteen.canteen)
  await expect(slot).toHaveText(String(otherCount))

  await page.goto(eventPath)
  await cancelEvent(page)
  await openStats()
  await expect(slot).toHaveText(String(schoolCount))
  await expect(page.getByTestId('initiated-count')).toHaveText('0')
})

test('login errors, empty filters and deleted detail remain recoverable', async ({ page }) => {
  const host = account('errors')
  await page.goto('/login')
  await login(page, host.username)
  await expect(page.getByRole('alert')).toBeVisible()
  await expect(page).toHaveURL(/\/login$/)
  await register(page, host)

  const date = page.getByLabel('日期', { exact: true })
  await expect(date).toHaveAttribute('placeholder', '年-月-日')
  await date.fill('2000-02-30')
  await expect(date).toHaveJSProperty('validationMessage', '请输入有效的日期（年-月-日）。')
  await date.fill('2000-01-01')
  await expect(date).toHaveJSProperty('validationMessage', '')
  await page.getByRole('button', { name: '筛选', exact: true }).click()
  await expect(page.getByText('没有符合条件的饭局', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: '重置', exact: true }).click()
  await expect(date).toHaveValue('')

  const eventPath = await createEvent(page, {
    ...firstCanteen,
    title: `${host.nickname} 临时饭局`,
    mealTime: `${beijingDateAfter(3)}T13:40`,
    capacity: 2,
    tags: ['清淡'],
  })
  await deleteEvent(page)
  await page.goto(eventPath)
  await expect(page.getByRole('alert')).toContainText('饭局不存在')

  await page.getByRole('button', { name: '退出登录', exact: true }).click()
  await expect(page).toHaveURL(/\/login(?:\?|$)/)
  await page.goto('/me')
  await expect(page).toHaveURL(/\/login(?:\?|$)/)
})
