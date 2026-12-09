import { type APIRequestContext, expect, test } from "@playwright/test"

import { firstSuperuser, firstSuperuserPassword } from "./config"
import { createUser } from "./utils/api"
import { randomEmail, randomPassword } from "./utils/random"
import { logInUser } from "./utils/user"

test.use({ storageState: { cookies: [], origins: [] } })
const api = `${process.env.VITE_API_URL ?? "http://localhost:8000"}/api/v1`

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
  const marker = crypto.randomUUID()
  async function position(title: string) {
    const response = await request.post(`${api}/job-positions/`, {
      headers,
      data: { title: `${title} ${marker}` },
    })
    expect(response.status()).toBe(201)
    return response.json() as Promise<{ id: string; title: string }>
  }
  async function candidate(positionId: string) {
    const response = await request.post(`${api}/candidates/`, {
      headers,
      data: {
        full_name: `Search ${marker}`,
        email: randomEmail(),
        job_position_id: positionId,
      },
    })
    expect(response.status()).toBe(201)
    return response.json() as Promise<{ id: string; email: string }>
  }
  return { email, password, headers, marker, position, candidate }
}

test("Admin searches positions with counts and combines derived candidate filters", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const first = await hr.position("Backend")
  const second = await hr.position("Frontend")
  const interviewing = await hr.candidate(first.id)
  await hr.candidate(first.id)
  await hr.candidate(second.id)
  const draft = await request.post(`${api}/sessions/`, {
    headers: hr.headers,
    data: {
      candidate_id: interviewing.id,
      question_count: 1,
      duration_minutes: 10,
    },
  })
  expect(draft.status()).toBe(201)
  const sessionId = (await draft.json()).id
  const question = await request.post(`${api}/questions/`, {
    headers: hr.headers,
    data: {
      content: "Explain a transaction",
      skill: "SQL",
      difficulty: "easy",
      status: "active",
    },
  })
  expect(question.status()).toBe(201)
  expect(
    (
      await request.put(`${api}/sessions/${sessionId}/questions`, {
        headers: hr.headers,
        data: { question_ids: [(await question.json()).id] },
      })
    ).ok(),
  ).toBeTruthy()
  expect(
    (
      await request.put(`${api}/sessions/${sessionId}/criteria`, {
        headers: hr.headers,
        data: { items: [{ name: "SQL", weight_percent: 100 }] },
      })
    ).ok(),
  ).toBeTruthy()
  expect(
    (
      await request.post(`${api}/sessions/${sessionId}/open`, {
        headers: hr.headers,
      })
    ).ok(),
  ).toBeTruthy()
  expect(
    (
      await request.patch(`${api}/job-positions/${second.id}`, {
        headers: hr.headers,
        data: { status: "closed" },
      })
    ).ok(),
  ).toBeTruthy()

  await logInUser(page, firstSuperuser, firstSuperuserPassword)
  await page.goto("/job-positions")
  await page.getByLabel("Search positions").fill(hr.marker.toUpperCase())
  const cards = page.getByTestId("position-card")
  await expect(cards).toHaveCount(2)
  await expect(cards.filter({ hasText: first.title })).toContainText(
    "2 candidates",
  )
  await expect(cards.filter({ hasText: second.title })).toContainText(
    "1 candidate",
  )
  await page.getByLabel("Status", { exact: true }).selectOption("closed")
  await expect(cards).toHaveCount(1)
  await expect(cards.first()).toContainText(second.title)
  await expect(
    page.getByRole("button", { name: /add position|edit|delete/i }),
  ).toHaveCount(0)

  await page.goto("/candidates")
  await page.getByLabel("Search candidates").fill(hr.marker)
  await page.getByLabel("Filter by position").selectOption(first.id)
  await page.getByLabel("Filter by status").selectOption("interviewing")
  const row = page.getByRole("row").filter({ hasText: interviewing.email })
  await expect(row).toBeVisible()
  await expect(row).toContainText("Interviewing")
  await page
    .getByLabel("Search candidates")
    .fill(interviewing.email.toUpperCase())
  await expect(row).toBeVisible()
  await page.getByLabel("Filter by position").selectOption(second.id)
  await expect(page.getByText("No candidates found.")).toBeVisible()
  await expect(
    page.getByRole("button", { name: /add candidate|edit|delete/i }),
  ).toHaveCount(0)
})

test("Position search and status changes reset pagination on mobile", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const positions = []
  for (let index = 0; index < 51; index++) {
    positions.push(
      await hr.position(index === 0 ? "Unique Backend" : "Frontend"),
    )
  }
  const selected = positions[0]
  await hr.candidate(selected.id)
  expect(
    (
      await request.patch(`${api}/job-positions/${selected.id}`, {
        headers: hr.headers,
        data: { status: "closed" },
      })
    ).ok(),
  ).toBeTruthy()
  await page.setViewportSize({ width: 390, height: 844 })
  await logInUser(page, hr.email, hr.password)
  await page.goto("/job-positions")
  await page.getByLabel("Search positions").fill(hr.marker)
  const cards = page.getByTestId("position-card")
  await expect(cards).toHaveCount(50)
  await page.getByRole("button", { name: "Next", exact: true }).click()
  await expect(cards).toHaveCount(1)
  await expect(page.getByText("Page 2")).toBeVisible()
  await page.getByLabel("Status", { exact: true }).selectOption("closed")
  await expect(cards).toHaveCount(1)
  await expect(cards.first()).toContainText(selected.title)
  await expect(cards.first()).toContainText("1 candidate")
  await page.getByLabel("Status", { exact: true }).selectOption("")
  await expect(cards).toHaveCount(50)
  await page.getByRole("button", { name: "Next", exact: true }).click()
  await expect(page.getByText("Page 2")).toBeVisible()
  await page.getByLabel("Search positions").fill(`Unique Backend ${hr.marker}`)
  await expect(cards).toHaveCount(1)
  await expect(cards.first()).toContainText(selected.title)
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy()
})
