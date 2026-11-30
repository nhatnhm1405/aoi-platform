import {
  type APIRequestContext,
  expect,
  type Page,
  test,
} from "@playwright/test"

import { firstSuperuser, firstSuperuserPassword } from "./config"
import { createUser } from "./utils/api"
import { randomEmail, randomPassword } from "./utils/random"
import { logInUser } from "./utils/user"

test.use({
  storageState: { cookies: [], origins: [] },
  timezoneId: "Asia/Ho_Chi_Minh",
})
const apiURL = process.env.VITE_API_URL ?? "http://localhost:8000"
const api = `${apiURL}/api/v1`

test.beforeEach(async ({ page }) => {
  // Internal HTTP origins, including CI, do not expose randomUUID.
  await page.addInitScript(() => {
    Object.defineProperty(window.crypto, "randomUUID", {
      value: undefined,
      configurable: true,
    })
  })
})
async function prepare(request: APIRequestContext) {
  const email = randomEmail()
  const password = randomPassword()
  await createUser({ email, password, role: "hr" })
  const login = await request.post(`${api}/auth/login`, {
    form: { username: email, password },
  })
  expect(login.ok()).toBeTruthy()
  const headers = {
    Authorization: `Bearer ${(await login.json()).access_token}`,
  }
  const positionResponse = await request.post(`${api}/job-positions/`, {
    headers,
    data: { title: `Session position ${crypto.randomUUID()}` },
  })
  expect(positionResponse.status()).toBe(201)
  const position = await positionResponse.json()
  const candidateEmail = randomEmail()
  const candidateResponse = await request.post(`${api}/candidates/`, {
    headers,
    data: {
      full_name: "Session Candidate",
      email: candidateEmail,
      job_position_id: position.id,
    },
  })
  expect(candidateResponse.status()).toBe(201)
  const candidate = await candidateResponse.json()
  async function question(
    skill: string,
    changes: Record<string, unknown> = {},
  ) {
    const result = await request.post(`${api}/questions/`, {
      headers,
      data: {
        content: `${skill} question ${crypto.randomUUID()}`,
        skill,
        difficulty: "medium",
        job_position_id: position.id,
        ...changes,
      },
    })
    expect(result.status()).toBe(201)
    return result.json()
  }
  const questions = [
    await question("SQL"),
    await question("Python", { job_position_id: null }),
    await question("Communication"),
  ]
  return { email, password, headers, position, candidate, questions, question }
}

async function openCreate(page: Page, hr: Awaited<ReturnType<typeof prepare>>) {
  await logInUser(page, hr.email, hr.password)
  await page.goto("/candidates")
  await page
    .getByRole("textbox", { name: "Search candidates" })
    .fill(hr.candidate.email)
  await page
    .getByRole("row")
    .filter({ hasText: hr.candidate.email })
    .getByRole("button", { name: "View", exact: true })
    .click()
  await page
    .getByRole("button", { name: "Create session", exact: true })
    .click()
  await expect(page.getByRole("dialog")).toContainText(
    "Create interview session",
  )
}

async function addQuestion(page: Page, content: string) {
  const available = page.getByRole("region", { name: "Available questions" })
  await available
    .locator("div.rounded-md")
    .filter({ hasText: content })
    .getByRole("button", { name: "Add question", exact: true })
    .click()
}

test("HR opens a session and reissues its candidate link", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const created = await request.post(`${api}/sessions/`, {
    headers: hr.headers,
    data: {
      candidate_id: hr.candidate.id,
      question_count: 1,
      duration_minutes: 30,
    },
  })
  expect(created.status()).toBe(201)
  const session = await created.json()
  const sessionUrl = `${api}/sessions/${session.id}`
  await request.put(`${sessionUrl}/questions`, {
    headers: hr.headers,
    data: { question_ids: [hr.questions[0].id] },
  })
  await request.put(`${sessionUrl}/criteria`, {
    headers: hr.headers,
    data: { items: [{ name: "SQL", weight_percent: 100 }] },
  })
  await page.addInitScript(() =>
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText: async () => {} },
      configurable: true,
    }),
  )
  await logInUser(page, hr.email, hr.password)
  await page.goto(`/sessions/${session.id}`)
  await page.getByRole("button", { name: "Open session" }).click()
  const link = page.getByLabel("Candidate link")
  await expect(link).toHaveValue(/\/join\//)
  const oldLink = await link.inputValue()
  await page.getByRole("button", { name: "Copy link" }).click()
  await expect(page.getByRole("button", { name: "Copied" })).toBeVisible()
  page.once("dialog", (dialog) => dialog.accept())
  await page.getByRole("button", { name: "Reissue link" }).click()
  await expect(link).not.toHaveValue(oldLink)
  await page.reload()
  await expect(page.getByLabel("Candidate link")).toHaveCount(0)
  await expect(page.getByRole("button", { name: "Reissue link" })).toBeVisible()
})

test("a stale page shows the current status after an open conflict", async ({
  page,
  request,
}) => {
  const errors: string[] = []
  page.on("pageerror", (error) => errors.push(error.message))
  const hr = await prepare(request)
  const created = await request.post(`${api}/sessions/`, {
    headers: hr.headers,
    data: {
      candidate_id: hr.candidate.id,
      question_count: 1,
      duration_minutes: 30,
    },
  })
  const session = await created.json()
  const sessionUrl = `${api}/sessions/${session.id}`
  await request.put(`${sessionUrl}/questions`, {
    headers: hr.headers,
    data: { question_ids: [hr.questions[0].id] },
  })
  await request.put(`${sessionUrl}/criteria`, {
    headers: hr.headers,
    data: { items: [{ name: "SQL", weight_percent: 100 }] },
  })
  await logInUser(page, hr.email, hr.password)
  await page.goto(`/sessions/${session.id}`)
  await expect(page.getByRole("button", { name: "Open session" })).toBeVisible()
  // Another tab opens the session while this page still shows the draft.
  const opened = await request.post(`${sessionUrl}/open`, {
    headers: hr.headers,
  })
  expect(opened.status()).toBe(200)
  await page.getByRole("button", { name: "Open session" }).click()
  await expect(page.getByRole("alert")).toContainText("Session is not a draft")
  await expect(page.getByRole("button", { name: "Reissue link" })).toBeVisible()
  await expect(page.getByLabel("Candidate link")).toHaveCount(0)
  expect(errors).toEqual([])
})

test("opening errors and admin read-only on mobile", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const created = await request.post(`${api}/sessions/`, {
    headers: hr.headers,
    data: {
      candidate_id: hr.candidate.id,
      question_count: 1,
      duration_minutes: 30,
    },
  })
  const session = await created.json()
  await page.setViewportSize({ width: 390, height: 844 })
  await logInUser(page, hr.email, hr.password)
  await page.goto(`/sessions/${session.id}`)
  await page.getByRole("button", { name: "Open session" }).click()
  await expect(page.getByRole("alert")).toContainText("At least one question")
  await page.evaluate(() => localStorage.clear())
  await page.goto("/login")
  await logInUser(page, firstSuperuser, firstSuperuserPassword)
  await page.goto(`/sessions/${session.id}`)
  await expect(page.getByText("Read-only session configuration.")).toBeVisible()
  await expect(page.getByRole("button", { name: "Open session" })).toHaveCount(
    0,
  )
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true)
})

test("HR creates, configures, reloads and reopens a draft session", async ({
  page,
  request,
}, testInfo) => {
  const hr = await prepare(request)
  const draft = await hr.question("Draft", { status: "draft" })
  const archived = await hr.question("Archived", { status: "archived" })
  const otherPosition = await request.post(`${api}/job-positions/`, {
    headers: hr.headers,
    data: { title: "Other position" },
  })
  const wrongPosition = await hr.question("Other", {
    job_position_id: (await otherPosition.json()).id,
  })
  await openCreate(page, hr)
  await page.getByLabel("Number of questions").fill("2")
  await page.getByLabel("Duration (minutes)").fill("25")
  await page
    .getByLabel("Available from", { exact: true })
    .fill("2026-12-01T09:00")
  await page
    .getByLabel("Available until", { exact: true })
    .fill("2026-12-01T17:00")
  await page.getByLabel("Require camera check").check()
  await page.getByRole("button", { name: "Create draft", exact: true }).click()
  await expect(page).toHaveURL(/\/sessions\/[\w-]+$/)
  const url = page.url()
  const sessionId = url.split("/").at(-1)!
  await expect(
    page.getByRole("heading", { name: "Interview session", exact: true }),
  ).toBeVisible()
  const available = page.getByRole("region", { name: "Available questions" })
  for (const question of [draft, archived, wrongPosition])
    await expect(
      available.getByText(question.content, { exact: true }),
    ).toHaveCount(0)
  for (const question of hr.questions) await addQuestion(page, question.content)
  await page
    .getByRole("button", { name: "Move question 1 down", exact: true })
    .click()
  await page
    .getByRole("button", { name: "Save questions", exact: true })
    .click()
  await expect(
    page.getByText("Questions saved.", { exact: true }),
  ).toBeVisible()
  await page
    .getByRole("button", { name: "Suggest from saved questions", exact: true })
    .click()
  const criteria = page.getByRole("region", {
    name: "Session criteria",
    exact: true,
  })
  await expect(
    criteria.getByLabel("Name", { exact: true }).first(),
  ).toHaveValue("Python")
  await expect(
    criteria.getByLabel("Weight (%)", { exact: true }).first(),
  ).toHaveValue("33.34")
  await page.getByRole("button", { name: "Save criteria", exact: true }).click()
  await expect(page.getByText("Criteria saved.", { exact: true })).toBeVisible()
  await criteria
    .getByLabel("Name", { exact: true })
    .first()
    .fill("Custom criterion")
  await criteria.getByLabel("Weight (%)", { exact: true }).first().fill("25")
  await page
    .getByRole("button", { name: "Suggest from saved questions", exact: true })
    .click()
  await expect(
    page.getByRole("group", { name: "Replace criteria confirmation" }),
  ).toBeVisible()
  await page
    .getByRole("button", { name: "Keep current criteria", exact: true })
    .click()
  await expect(
    criteria.getByLabel("Name", { exact: true }).first(),
  ).toHaveValue("Custom criterion")
  // Saving settings/questions must not overwrite unsaved criterion edits.
  await page.getByLabel("Duration (minutes)").fill("35")
  await page.getByRole("button", { name: "Save settings", exact: true }).click()
  await expect(page.getByText("Settings saved.", { exact: true })).toBeVisible()
  await expect(
    criteria.getByLabel("Name", { exact: true }).first(),
  ).toHaveValue("Custom criterion")
  await page.getByRole("button", { name: "Save criteria", exact: true }).click()
  await expect(page.getByText("Criteria saved.", { exact: true })).toBeVisible()
  await page.reload()
  await expect(page.getByLabel("Duration (minutes)")).toHaveValue("35")
  await expect(
    criteria.getByLabel("Name", { exact: true }).first(),
  ).toHaveValue("Custom criterion")
  await expect(
    criteria.getByLabel("Weight (%)", { exact: true }).first(),
  ).toHaveValue("25")
  const detail = await (
    await request.get(`${api}/sessions/${sessionId}`, { headers: hr.headers })
  ).json()
  expect(detail.status).toBe("draft")
  expect(detail.available_from).toBe("2026-12-01T02:00:00Z")
  expect(detail.available_until).toBe("2026-12-01T10:00:00Z")
  expect(detail.weight_total).toBe(91.66)
  expect(
    detail.questions.map(
      (question: { question_id: string }) => question.question_id,
    ),
  ).toEqual([hr.questions[1].id, hr.questions[0].id, hr.questions[2].id])
  await page.screenshot({
    path: testInfo.outputPath("session-desktop.png"),
    fullPage: true,
  })
  await page
    .getByRole("link", { name: "Back to candidates", exact: true })
    .click()
  await page
    .getByRole("textbox", { name: "Search candidates" })
    .fill(hr.candidate.email)
  await page
    .getByRole("row")
    .filter({ hasText: hr.candidate.email })
    .getByRole("button", { name: "View", exact: true })
    .click()
  await page
    .getByRole("link", { name: "View configuration", exact: true })
    .click()
  await expect(page).toHaveURL(url)
})

test("Admin sees session configuration with no write controls", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const created = await request.post(`${api}/sessions/`, {
    headers: hr.headers,
    data: {
      candidate_id: hr.candidate.id,
      question_count: 1,
      duration_minutes: 20,
    },
  })
  expect(created.status()).toBe(201)
  const session = await created.json()
  await request.put(`${api}/sessions/${session.id}/questions`, {
    headers: hr.headers,
    data: { question_ids: [hr.questions[0].id] },
  })
  await request.put(`${api}/sessions/${session.id}/criteria`, {
    headers: hr.headers,
    data: { items: [{ name: "SQL", weight_percent: 100 }] },
  })
  await logInUser(page, firstSuperuser, firstSuperuserPassword)
  await page.goto("/candidates")
  await page
    .getByRole("textbox", { name: "Search candidates" })
    .fill(hr.candidate.email)
  await page
    .getByRole("row")
    .filter({ hasText: hr.candidate.email })
    .getByRole("button", { name: "View", exact: true })
    .click()
  await expect(
    page.getByRole("button", { name: "Create session", exact: true }),
  ).toHaveCount(0)
  await page
    .getByRole("link", { name: "View configuration", exact: true })
    .click()
  await expect(
    page.getByText("Read-only session configuration.", { exact: true }),
  ).toBeVisible()
  await expect(page.getByLabel("Duration (minutes)")).toBeDisabled()
  await expect(
    page
      .getByRole("region", { name: "Session criteria", exact: true })
      .getByLabel("Name", { exact: true }),
  ).toBeDisabled()
  for (const name of [
    "Save settings",
    "Save questions",
    "Save criteria",
    "Add criterion",
    "Suggest from saved questions",
  ])
    await expect(page.getByRole("button", { name, exact: true })).toHaveCount(0)
  await expect(
    page.getByRole("list", { name: "Selected questions" }),
  ).toContainText(hr.questions[0].content)
})

test("HR recovers from closed position, question changes and invalid criteria", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  await request.patch(`${api}/job-positions/${hr.position.id}`, {
    headers: hr.headers,
    data: { status: "closed" },
  })
  await openCreate(page, hr)
  await page.getByRole("button", { name: "Create draft", exact: true }).click()
  await expect(page.getByRole("alert")).toHaveText(
    "Cannot create a session for a closed position",
  )
  await request.patch(`${api}/job-positions/${hr.position.id}`, {
    headers: hr.headers,
    data: { status: "open" },
  })
  await page.getByRole("button", { name: "Create draft", exact: true }).click()
  await expect(page).toHaveURL(/\/sessions\/[\w-]+$/)
  await addQuestion(page, hr.questions[0].content)
  await request.patch(`${api}/questions/${hr.questions[0].id}`, {
    headers: hr.headers,
    data: { status: "archived" },
  })
  await page
    .getByRole("button", { name: "Save questions", exact: true })
    .click()
  await expect(page.getByRole("alert")).toHaveText(
    "Some questions are no longer available for this position",
  )
  await page
    .getByRole("button", { name: "Remove question 1", exact: true })
    .click()
  await addQuestion(page, hr.questions[1].content)
  await page
    .getByRole("button", { name: "Save questions", exact: true })
    .click()
  await expect(
    page.getByText("Questions saved.", { exact: true }),
  ).toBeVisible()
  await page.getByRole("button", { name: "Add criterion", exact: true }).click()
  await page.getByRole("button", { name: "Add criterion", exact: true }).click()
  const criteria = page.getByRole("region", {
    name: "Session criteria",
    exact: true,
  })
  const names = criteria.getByLabel("Name", { exact: true })
  await names.nth(0).fill("Duplicate")
  await names.nth(1).fill("Duplicate")
  await page.getByRole("button", { name: "Save criteria", exact: true }).click()
  await expect(criteria.getByRole("alert")).toContainText(
    "Criterion names must be unique",
  )
  await expect(names.nth(0)).toHaveValue("Duplicate")
  await names.nth(1).fill("Distinct")
  await page.getByRole("button", { name: "Save criteria", exact: true }).click()
  await expect(page.getByText("Criteria saved.", { exact: true })).toBeVisible()
})

test("Mobile session setup wraps long content without horizontal overflow", async ({
  page,
  request,
}, testInfo) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const hr = await prepare(request)
  const long = await hr.question("x".repeat(100), { content: "q".repeat(1500) })
  const errors: string[] = []
  page.on("pageerror", (error) => errors.push(error.message))
  await openCreate(page, hr)
  await expect(page.getByRole("dialog")).toBeVisible()
  expect(
    await page
      .getByRole("dialog")
      .evaluate((element) => element.scrollWidth <= element.clientWidth),
  ).toBeTruthy()
  await page.getByRole("button", { name: "Create draft", exact: true }).click()
  await expect(page).toHaveURL(/\/sessions\/[\w-]+$/)
  await page
    .getByRole("textbox", { name: "Search available questions" })
    .fill(long.content.slice(0, 40))
  await addQuestion(page, long.content)
  await page
    .getByRole("button", { name: "Save questions", exact: true })
    .click()
  await expect(
    page.getByText("Questions saved.", { exact: true }),
  ).toBeVisible()
  await page
    .getByRole("button", { name: "Suggest from saved questions", exact: true })
    .click()
  await page.getByRole("button", { name: "Save criteria", exact: true }).click()
  await expect(page.getByText("Criteria saved.", { exact: true })).toBeVisible()
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy()
  expect(errors).toEqual([])
  await page.screenshot({
    path: testInfo.outputPath("session-mobile.png"),
    fullPage: true,
  })
})

test("Question picker loads beyond the first API page", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const target = hr.questions[1]
  const placeholders = Array.from({ length: 200 }, (_, index) => ({
    ...target,
    id: crypto.randomUUID(),
    content: `Page one question ${index}`,
  }))
  await page.route(/\/api\/v1\/questions\/\?/, async (route) => {
    const url = new URL(route.request().url())
    if (url.searchParams.get("shared") !== "true") return route.continue()
    const skip = Number(url.searchParams.get("skip") ?? 0)
    await route.fulfill({
      json: { data: skip === 0 ? placeholders : [target], count: 201 },
    })
  })
  await openCreate(page, hr)
  await page.getByRole("button", { name: "Create draft", exact: true }).click()
  await expect(page).toHaveURL(/\/sessions\/[\w-]+$/)
  await page
    .getByRole("textbox", { name: "Search available questions" })
    .fill(target.content)
  await addQuestion(page, target.content)
  await page
    .getByRole("button", { name: "Save questions", exact: true })
    .click()
  await expect(
    page.getByText("Questions saved.", { exact: true }),
  ).toBeVisible()
})
