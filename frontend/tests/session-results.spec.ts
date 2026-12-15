import {
  type APIRequestContext,
  expect,
  type Page,
  test,
} from "@playwright/test"
import { createInterviewSession } from "./utils/candidate-session"

const api = `${process.env.VITE_API_URL ?? "http://localhost:8000"}/api/v1/candidate`

async function prepare(page: Page, request: APIRequestContext, admin = false) {
  const fixture = await createInterviewSession(request)
  const id = fixture.sessionUrl.split("/").pop()
  if (!admin) {
    await page.addInitScript(
      (token) => localStorage.setItem("access_token", token),
      fixture.headers.Authorization.slice(7),
    )
  }
  const headers = { "X-Session-Token": fixture.path.split("/").pop() ?? "" }
  const start = await request.post(`${api}/session/start`, { headers })
  expect(start.ok()).toBeTruthy()
  const answer = await request.post(
    `${api}/turns/${(await start.json()).turn_id}/answer/text`,
    { headers, data: { text: "I coordinated the release." } },
  )
  expect((await answer.json()).session_state).toBe("completed")
  return { ...fixture, detail: `/sessions/${id}` }
}

test("HR opens results from the list and records a decision", async ({
  page,
  request,
}) => {
  const { detail } = await prepare(page, request)
  await page.goto("/sessions")
  await page.locator(`a[href="${detail}"]`).click()
  await expect(page.getByText("I coordinated the release.")).toBeVisible()
  await expect(page.getByText("Overall score")).toBeVisible()
  await expect(page.getByText("Weight 100%")).toBeVisible()
  await expect(page.getByText("Overall feedback")).toBeVisible()
  await page.screenshot({
    path: test.info().outputPath("results.png"),
    fullPage: true,
  })
  await page.getByRole("tab", { name: "Session details" }).click()
  await expect(page.getByText("I coordinated the release.")).toBeHidden()
  await page.getByRole("tab", { name: "Results" }).click()
  const submit = page.getByRole("button", { name: "Submit decision" })
  await expect(submit).toBeDisabled()
  await page.getByLabel("Pass", { exact: true }).check()
  await page.getByLabel("Note (optional)").fill("Strong evidence")
  await submit.click()
  await page.getByRole("button", { name: "Cancel" }).click()
  await submit.click()
  await page.getByRole("button", { name: "Confirm", exact: true }).click()
  await expect(page.getByText("Strong evidence")).toBeVisible()
  await page.reload()
  await expect(page.getByText(/Recorded by Test User/)).toBeVisible()
  await expect(page.getByText("Pass", { exact: true })).toBeVisible()
  await expect(submit).toHaveCount(0)
  await page.getByRole("link", { name: "Back to sessions" }).click()
  await expect(
    page
      .getByTestId("session-row")
      .filter({ has: page.locator(`a[href="${detail}"]`) }),
  ).toContainText("Pass")
})

for (const role of ["admin", "hr"] as const) {
  test(`${role} sees a failed evaluation on mobile`, async ({
    page,
    request,
  }) => {
    await page.setViewportSize({ width: 390, height: 844 })
    const { detail } = await prepare(page, request, role === "admin")
    await page.route("**/evaluation", (route) =>
      route.fulfill({
        json: { status: "failed", answered_count: 1, scores: [] },
      }),
    )
    await page.goto(detail)
    await expect(page.getByText(/AI evaluation failed/)).toBeVisible()
    await expect(page.getByText("I coordinated the release.")).toBeVisible()
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true)
    const retry = page.getByRole("button", { name: "Retry evaluation" })
    if (role === "admin") {
      await expect(retry).toHaveCount(0)
      await expect(page.getByRole("radio")).toHaveCount(0)
      await expect(
        page.getByRole("button", { name: "Submit decision" }),
      ).toHaveCount(0)
      return
    }
    await expect(retry).toBeVisible()
    await page.screenshot({
      path: test.info().outputPath("results-mobile.png"),
      fullPage: true,
    })
    await page.getByLabel("Fail", { exact: true }).check()
    await page.getByRole("button", { name: "Submit decision" }).click()
    await page.getByRole("button", { name: "Confirm", exact: true }).click()
    await expect(page.getByText("No note")).toBeVisible()
    await expect(page.getByText("Fail", { exact: true })).toBeVisible()
  })
}

test("retry polls until the report is ready and refreshes a decision made elsewhere", async ({
  page,
  request,
}) => {
  const { detail, sessionUrl, headers } = await prepare(page, request)
  let state = "failed"
  await page.route("**/evaluation", (route) =>
    state === "completed"
      ? route.continue()
      : route.fulfill({
          json: { status: state, answered_count: 1, scores: [] },
        }),
  )
  await page.route("**/evaluation/retry", (route) => {
    expect(route.request().method()).toBe("POST")
    state = "processing"
    return route.fulfill({ status: 202, json: { status: state } })
  })
  await page.goto(detail)
  await expect(page.getByLabel("Pass", { exact: true })).toBeVisible()
  expect(
    (
      await request.put(`${sessionUrl}/decision`, {
        headers,
        data: { decision: "pass", note: "Recorded elsewhere" },
      })
    ).ok(),
  ).toBeTruthy()
  await page.getByRole("button", { name: "Retry evaluation" }).click()
  await expect(page.getByText(/Evaluation in progress/)).toBeVisible()
  await expect(page.getByText("Recorded elsewhere")).toBeVisible()
  await expect(page.getByRole("radio")).toHaveCount(0)
  state = "completed"
  await expect(page.getByText("Overall score")).toBeVisible({ timeout: 10000 })
})

test("open sessions do not request results", async ({ page, request }) => {
  const fixture = await createInterviewSession(request)
  const calls: string[] = []
  page.on("request", (req) => {
    if (/\/(transcript|evaluation)$/.test(req.url())) calls.push(req.url())
  })
  await page.goto(`/sessions/${fixture.sessionUrl.split("/").pop()}`)
  await expect(page.getByText("Read-only session configuration.")).toBeVisible()
  await expect(page.getByRole("tab", { name: "Results" })).toHaveCount(0)
  expect(calls).toEqual([])
})
