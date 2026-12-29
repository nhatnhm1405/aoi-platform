import {
  type APIRequestContext,
  expect,
  type Page,
  test,
} from "@playwright/test"

import { createUser } from "./utils/api"
import { randomEmail, randomPassword } from "./utils/random"
import { logInUser } from "./utils/user"

test.use({
  storageState: { cookies: [], origins: [] },
  timezoneId: "Asia/Ho_Chi_Minh",
})
const apiURL = process.env.VITE_API_URL ?? "http://localhost:8000"
const api = `${apiURL}/api/v1`

async function openLink(
  request: APIRequestContext,
  {
    fullName = "Join Candidate",
    session: changes = {},
  }: { fullName?: string; session?: Record<string, unknown> } = {},
) {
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
  const title = `Join position ${crypto.randomUUID()}`
  const position = await request.post(`${api}/job-positions/`, {
    headers,
    data: { title },
  })
  expect(position.status()).toBe(201)
  const candidateEmail = randomEmail()
  const candidate = await request.post(`${api}/candidates/`, {
    headers,
    data: {
      full_name: fullName,
      email: candidateEmail,
      job_position_id: (await position.json()).id,
    },
  })
  expect(candidate.status()).toBe(201)
  const question = await request.post(`${api}/questions/`, {
    headers,
    data: {
      content: `Join question ${crypto.randomUUID()}`,
      skill: "SQL",
      difficulty: "medium",
    },
  })
  expect(question.status()).toBe(201)
  const created = await request.post(`${api}/sessions/`, {
    headers,
    data: {
      candidate_id: (await candidate.json()).id,
      question_count: 1,
      duration_minutes: 30,
      ...changes,
    },
  })
  expect(created.status()).toBe(201)
  const sessionUrl = `${api}/sessions/${(await created.json()).id}`
  for (const [path, data] of [
    ["questions", { question_ids: [(await question.json()).id] }],
    ["criteria", { items: [{ name: "SQL", weight_percent: 100 }] }],
  ] as const) {
    const response = await request.put(`${sessionUrl}/${path}`, {
      headers,
      data,
    })
    expect(response.ok()).toBeTruthy()
  }
  const opened = await request.post(`${sessionUrl}/open`, { headers })
  expect(opened.ok()).toBeTruthy()
  const joinUrl = new URL((await opened.json()).join_url)
  return {
    path: joinUrl.pathname,
    token: joinUrl.pathname.split("/").pop() ?? "",
    hr: { email, password },
    candidate: { fullName, email: candidateEmail },
    title,
  }
}

function mockAccess(page: Page, body: Record<string, unknown>) {
  return page.route("**/api/v1/candidate/session", (route) =>
    route.fulfill({
      json: { server_time: new Date().toISOString(), ...body },
    }),
  )
}

test("Candidate opens the link and confirms their details", async ({
  page,
  request,
}) => {
  const link = await openLink(request)
  const sent = page.waitForRequest("**/api/v1/candidate/session")
  await page.goto(link.path)
  const headers = (await sent).headers()
  expect(headers["x-session-token"]).toBe(link.token)
  expect(headers.authorization).toBeUndefined()
  expect(new URL((await sent).url()).search).toBe("")

  await expect(
    page.getByRole("heading", { name: "Confirm your details" }),
  ).toBeVisible()
  await expect(page.getByText(link.candidate.fullName)).toBeVisible()
  await expect(page.getByText(link.candidate.email)).toBeVisible()
  await expect(page.getByText(link.title)).toBeVisible()
  // Only name, email and position are shown before confirming.
  await expect(page.locator("dt")).toHaveText(["Name", "Email", "Position"])
  await expect(page.getByRole("button")).toHaveText([
    "Confirm",
    "Something is wrong",
  ])
  await expect(page.locator('meta[name="referrer"]')).toHaveAttribute(
    "content",
    "no-referrer",
  )

  await page.getByRole("button", { name: "Confirm" }).click()
  await expect(
    page.getByRole("heading", { name: "Microphone check" }),
  ).toBeVisible()
})

for (const width of [1440, 390]) {
  test(`Wrong details show HR guidance without starting at ${width}px`, async ({
    page,
    request,
  }) => {
    await page.setViewportSize({ width, height: 844 })
    const link = await openLink(request)
    const starts: string[] = []
    page.on("request", (req) => {
      if (req.url().endsWith("/candidate/session/start"))
        starts.push(req.method())
    })
    await page.goto(link.path)
    const report = page.getByRole("button", { name: "Something is wrong" })
    await report.click()
    const dialog = page.getByRole("dialog", { name: "Contact HR" })
    await expect(dialog).toHaveAccessibleDescription(
      "Please contact HR to correct your details before starting the interview.",
    )
    await expect(dialog).toBeInViewport({ ratio: 1 })
    await expect(dialog.getByRole("link")).toHaveCount(0)
    await expect(page.getByRole("button", { name: "Confirm" })).toHaveCount(0)
    await expect(page.getByText("Microphone check")).toHaveCount(0)
    await dialog.getByRole("button", { name: "Close guidance" }).click()
    await expect(dialog).toBeHidden()
    await expect(report).toBeFocused()
    await expect(page.getByText(link.candidate.fullName)).toBeVisible()
    await report.click()
    await page.keyboard.press("Escape")
    await expect(dialog).toBeHidden()
    await page.getByRole("button", { name: "Confirm" }).click()
    await expect(
      page.getByRole("heading", { name: "Microphone check" }),
    ).toBeVisible()
    expect(starts).toEqual([])
  })
}

test("A link that is not open yet shows when it opens", async ({
  page,
  request,
}) => {
  const from = new Date(Date.now() + 2 * 60 * 60 * 1000)
  const link = await openLink(request, {
    session: {
      available_from: from.toISOString(),
      available_until: new Date(from.getTime() + 60 * 60 * 1000).toISOString(),
    },
  })
  await page.goto(link.path)
  await expect(
    page.getByRole("heading", { name: "Not open yet" }),
  ).toBeVisible()
  await expect(page.getByText(/You can join from/)).toBeVisible()
  await expect(page.getByText(/The link closes at/)).toBeVisible()
  await expect(page.getByText(link.candidate.fullName)).toHaveCount(0)
})

test("An invalid link does not sign staff out", async ({ page, request }) => {
  const link = await openLink(request)
  await logInUser(page, link.hr.email, link.hr.password)
  const sent = page.waitForRequest("**/api/v1/candidate/session")
  await page.goto("/join/not-a-real-token")
  // The staff JWT never reaches the candidate endpoint.
  expect((await sent).headers().authorization).toBeUndefined()
  await expect(
    page.getByRole("heading", { name: "Invalid link" }),
  ).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Something is wrong" }),
  ).toHaveCount(0)
  await page.waitForTimeout(500)
  await expect(page).toHaveURL(/\/join\/not-a-real-token$/)

  await page.goto("/")
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible()
})

for (const [state, heading, extra] of [
  ["expired", "Link expired", {}],
  ["cancelled", "Interview cancelled", {}],
  [
    "completed",
    "Thank you. You can close this tab.",
    { progress: { answered_base: 1, question_count: 1 } },
  ],
] as const) {
  test(`The ${state} state shows its message`, async ({ page }) => {
    await mockAccess(page, { access_state: state, ...extra })
    await page.goto("/join/some-token")
    await expect(page.getByRole("heading", { name: heading })).toBeVisible()
    await expect(
      page.getByRole("button", { name: "Something is wrong" }),
    ).toHaveCount(0)
    await expect(page.getByRole("button", { name: "Confirm" })).toHaveCount(0)
  })
}

const currentTurn = "**/api/v1/candidate/session/current-turn"

async function mockResumeConflict(page: Page, code: string, states: string[]) {
  let reads = 0
  await page.route("**/api/v1/candidate/session", (route) =>
    route.fulfill({
      json: { access_state: states[Math.min(reads++, states.length - 1)] },
    }),
  )
  await page.route(currentTurn, (route) =>
    route.fulfill({
      status: 409,
      json: { detail: { code } },
    }),
  )
  await page.goto("/join/resume-test")
  return () => reads
}

test("SESSION_ENDED shows completion without another session read", async ({
  page,
}) => {
  const reads = await mockResumeConflict(page, "SESSION_ENDED", ["in_progress"])
  await expect(
    page.getByRole("heading", { name: "Thank you. You can close this tab." }),
  ).toBeVisible()
  expect(reads()).toBe(1)
})

for (const [state, heading] of [
  ["completed", "Thank you. You can close this tab."],
  ["expired", "Link expired"],
  ["cancelled", "Interview cancelled"],
]) {
  test(`SESSION_NOT_AVAILABLE refreshes access and shows ${state}`, async ({
    page,
  }) => {
    const reads = await mockResumeConflict(page, "SESSION_NOT_AVAILABLE", [
      "in_progress",
      state,
    ])
    await expect(page.getByRole("heading", { name: heading })).toBeVisible()
    expect(reads()).toBe(2)
  })
}

test("SESSION_NOT_AVAILABLE polls every five seconds during grace", async ({
  page,
}) => {
  await page.clock.install()
  const reads = await mockResumeConflict(page, "SESSION_NOT_AVAILABLE", [
    "in_progress",
    "in_progress",
    "in_progress",
    "completed",
  ])
  await expect(
    page.getByText("Time is up, your interview is being finalized"),
  ).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Continue interview" }),
  ).toHaveCount(0)
  expect(reads()).toBe(2)
  await page.clock.fastForward(5000)
  await expect.poll(reads).toBe(3)
  await page.clock.fastForward(5000)
  await expect(
    page.getByRole("heading", { name: "Thank you. You can close this tab." }),
  ).toBeVisible()
  expect(reads()).toBe(4)
})

test("A connection error offers a retry", async ({ page, request }) => {
  const link = await openLink(request)
  await page.route("**/api/v1/candidate/session", (route) => route.abort())
  await page.goto(link.path)
  await expect(
    page.getByRole("heading", { name: "Cannot load the interview" }),
  ).toBeVisible({ timeout: 15_000 })
  await page.unroute("**/api/v1/candidate/session")
  await page.getByRole("button", { name: "Try again" }).click()
  await expect(
    page.getByRole("heading", { name: "Confirm your details" }),
  ).toBeVisible()
})

test("Mobile confirmation wraps long details without overflow", async ({
  page,
  request,
}) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const link = await openLink(request, {
    fullName: `Candidate ${"Averyveryverylongname".repeat(6)}`,
  })
  await page.goto(link.path)
  await expect(page.getByText(link.candidate.fullName)).toBeVisible()
  const overflow = await page.evaluate(
    () =>
      document.documentElement.scrollWidth -
      document.documentElement.clientWidth,
  )
  expect(overflow).toBe(0)
  await page.screenshot({
    path: "test-results/aoi22-join-mobile.png",
    fullPage: true,
  })
})
