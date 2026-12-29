import { expect, test } from "@playwright/test"

import type { DashboardSummary } from "../src/client"
import { firstSuperuser, firstSuperuserPassword } from "./config"
import { createUser } from "./utils/api"
import { randomEmail, randomPassword } from "./utils/random"
import { logInUser } from "./utils/user"

test.use({ storageState: { cookies: [], origins: [] } })

const sample: DashboardSummary = {
  job_positions: { open: 3, closed: 1 },
  candidates: {
    new: 4,
    interviewing: 2,
    awaiting_decision: 1,
    passed: 3,
    failed: 2,
  },
  sessions: {
    draft: 1,
    open: 2,
    in_progress: 0,
    completed: 6,
    cancelled: 1,
    expired: 1,
  },
  decisions: { pending: 1, pass: 3, fail: 2 },
}
const empty: DashboardSummary = {
  job_positions: { open: 0, closed: 0 },
  candidates: {
    new: 0,
    interviewing: 0,
    awaiting_decision: 0,
    passed: 0,
    failed: 0,
  },
  sessions: {
    draft: 0,
    open: 0,
    in_progress: 0,
    completed: 0,
    cancelled: 0,
    expired: 0,
  },
  decisions: { pending: 0, pass: 0, fail: 0 },
}

test("Admin sees counts and readable interview results on mobile", async ({
  page,
}) => {
  await page.route("**/api/v1/dashboard/summary", (route) =>
    route.fulfill({ json: sample }),
  )
  await page.setViewportSize({ width: 390, height: 844 })
  await logInUser(page, firstSuperuser, firstSuperuserPassword)
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible()
  for (const [group, total] of [
    ["job-positions", "4"],
    ["candidates", "12"],
    ["sessions", "11"],
  ]) {
    await expect(
      page.getByTestId(`summary-${group}`).getByTestId("total"),
    ).toHaveText(total)
  }
  const chart = page.getByRole("figure", { name: "Interview session results" })
  await expect(chart).toContainText("6 completed sessions")
  for (const [label, count] of [
    ["Pending", "1"],
    ["Pass", "3"],
    ["Fail", "2"],
  ]) {
    const row = chart
      .getByRole("term")
      .filter({ hasText: new RegExp(`^${label}$`) })
      .locator("..")
    await expect(row.getByRole("definition")).toHaveText(count)
  }
  await expect(
    page.getByRole("button", { name: /create|add|delete|edit/i }),
  ).toHaveCount(0)
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy()
})

test("Dashboard shows loading, empty data, and retries a failed refresh", async ({
  page,
}) => {
  let release: () => void = () => {}
  const pending = new Promise<void>((resolve) => {
    release = resolve
  })
  let fail = false
  await page.route("**/api/v1/dashboard/summary", async (route) => {
    await pending
    await route.fulfill(
      fail ? { status: 503, json: { detail: "Unavailable" } } : { json: empty },
    )
  })
  await logInUser(page, firstSuperuser, firstSuperuserPassword)
  await expect(page.getByText("Loading dashboard...")).toBeVisible()
  release()
  await expect(page.getByText("No completed sessions yet.")).toBeVisible()
  await expect(page.getByTestId("total")).toHaveText(["0", "0", "0"])
  fail = true
  await page.getByRole("button", { name: "Refresh", exact: true }).click()
  await expect(page.getByRole("alert")).toContainText(
    "Unable to load dashboard.",
  )
  fail = false
  await page.getByRole("button", { name: "Try again" }).click()
  await expect(page.getByText("No completed sessions yet.")).toBeVisible()
  await expect(page.getByRole("alert")).toHaveCount(0)
})

test("HR reads live dashboard data and opens the recruitment lists", async ({
  page,
  request,
}) => {
  const email = randomEmail()
  const password = randomPassword()
  await createUser({ email, password, role: "hr" })
  await logInUser(page, email, password)
  const token = await page.evaluate(() => localStorage.getItem("access_token"))
  const api = `${process.env.VITE_API_URL ?? "http://localhost:8000"}/api/v1`
  const headers = { Authorization: `Bearer ${token}` }
  await expect(page.getByTestId("summary-job-positions")).toBeVisible()
  const position = await request.post(`${api}/job-positions/`, {
    headers,
    data: { title: `Dashboard ${crypto.randomUUID()}` },
  })
  expect(position.status()).toBe(201)
  // Compare with the response used by this refresh: other tests may create
  // positions concurrently when the suite is run with multiple workers.
  const refreshed = page.waitForResponse(
    (response) =>
      response.url().endsWith("/api/v1/dashboard/summary") &&
      response.status() === 200,
  )
  await page.getByRole("button", { name: "Refresh", exact: true }).click()
  const expected: DashboardSummary = await (await refreshed).json()
  await expect(
    page.getByTestId("summary-job-positions").getByTestId("total"),
  ).toHaveText(
    (
      expected.job_positions.open + expected.job_positions.closed
    ).toLocaleString(),
  )
  await page.getByTestId("summary-candidates").getByRole("link").click()
  await expect(page).toHaveURL("/candidates")
  await page.goto("/")
  await page.getByTestId("summary-job-positions").getByRole("link").click()
  await expect(page).toHaveURL("/job-positions")
})
