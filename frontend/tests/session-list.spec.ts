import { type APIRequestContext, expect, test } from "@playwright/test"

import { firstSuperuser, firstSuperuserPassword } from "./config"
import { createUser } from "./utils/api"
import { randomEmail, randomPassword } from "./utils/random"
import { logInUser } from "./utils/user"

test.use({ storageState: { cookies: [], origins: [] } })
const apiURL = process.env.VITE_API_URL ?? "http://localhost:8000"
const api = `${apiURL}/api/v1`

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
  const suffix = Math.random().toString(36).slice(2, 10)
  async function position(title: string) {
    const response = await request.post(`${api}/job-positions/`, {
      headers,
      data: { title: `${title} ${suffix}` },
    })
    expect(response.status()).toBe(201)
    return response.json()
  }
  async function candidate(name: string, positionId: string) {
    const response = await request.post(`${api}/candidates/`, {
      headers,
      data: {
        full_name: `${name} ${suffix}`,
        email: randomEmail(),
        job_position_id: positionId,
      },
    })
    expect(response.status()).toBe(201)
    return response.json()
  }
  async function session(candidateId: string, questionCount = 3) {
    const response = await request.post(`${api}/sessions/`, {
      headers,
      data: {
        candidate_id: candidateId,
        question_count: questionCount,
        duration_minutes: 20,
      },
    })
    expect(response.status()).toBe(201)
    return response.json()
  }
  return { email, password, headers, position, candidate, session }
}

test("HR lists, filters and opens interview sessions", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const backend = await hr.position("Backend")
  const frontend = await hr.position("Frontend")
  const alice = await hr.candidate("Alice", backend.id)
  const bob = await hr.candidate("Bob", frontend.id)
  const aliceSession = await hr.session(alice.id, 4)
  await hr.session(bob.id)

  await logInUser(page, hr.email, hr.password)
  // The loaded dashboard also links to sessions. Exercise that state so this
  // selector cannot pass merely because the summary has not arrived yet.
  await expect(page.getByTestId("summary-sessions")).toBeVisible()
  await page.getByRole("link", { name: "Sessions", exact: true }).click()
  await expect(
    page.getByRole("heading", { name: "Interview sessions" }),
  ).toBeVisible()

  await page.getByLabel("Filter by position").selectOption(backend.id)
  const rows = page.getByTestId("session-row")
  await expect(rows).toHaveCount(1)
  const row = rows.first()
  await expect(row).toContainText(alice.full_name)
  await expect(row).toContainText(backend.title)
  await expect(row).toContainText("Draft")
  await expect(row).toContainText("0/4")
  await expect(row).toContainText("Pending")

  await page.getByLabel("Filter by status").selectOption("open")
  await expect(page.getByText("No sessions found.")).toBeVisible()
  await page.getByLabel("Filter by status").selectOption("draft")
  await expect(rows).toHaveCount(1)

  await row.getByRole("link", { name: "View" }).click()
  await page.waitForURL(`/sessions/${aliceSession.id}`)
  await expect(page.getByText(alice.full_name).first()).toBeVisible()
})

test("Admin reads sessions on mobile without horizontal overflow", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const position = await hr.position(
    `Very long position title ${"x".repeat(80)}`,
  )
  const candidate = await hr.candidate(
    `Candidate ${"long-name-".repeat(8)}`,
    position.id,
  )
  await hr.session(candidate.id)

  await page.setViewportSize({ width: 390, height: 844 })
  await logInUser(page, firstSuperuser, firstSuperuserPassword)
  await page.goto("/sessions")
  await page.getByLabel("Filter by position").selectOption(position.id)
  const rows = page.getByTestId("session-row")
  await expect(rows).toHaveCount(1)
  await expect(rows.first()).toContainText("0/3")
  await expect(
    page.getByRole("button", { name: /open session|edit|delete/i }),
  ).toHaveCount(0)
  expect(
    await page.evaluate(
      () =>
        document.documentElement.scrollWidth <=
        document.documentElement.clientWidth,
    ),
  ).toBeTruthy()
})
