import { expect, test } from "@playwright/test"

import { createInterviewSession } from "./utils/candidate-session"

const origin = new URL(
  process.env.PLAYWRIGHT_BASE_URL ?? "http://localhost:5173",
).origin

test.use({
  storageState: { cookies: [], origins: [] },
  permissions: ["microphone"],
  channel: "chromium",
  launchOptions: {
    args: [
      "--use-fake-device-for-media-stream",
      `--unsafely-treat-insecure-origin-as-secure=${origin}`,
    ],
  },
})

for (const colorScheme of ["light", "dark"] as const) {
  for (const width of [1440, 390]) {
    test.describe(`${colorScheme} ${width}px`, () => {
      test.use({ colorScheme, viewport: { width, height: 900 } })
      test("real API joins, checks mic, answers two questions and completes", async ({
        page,
        request,
      }, testInfo) => {
        await page.addInitScript(
          (theme) => localStorage.setItem("vite-ui-theme", theme),
          colorScheme,
        )
        const fixture = await createInterviewSession(request, 2)
        await page.goto(fixture.path)
        await expect(
          page.getByRole("heading", { name: "Confirm your details" }),
        ).toBeVisible()
        await expect(
          page.getByText("Interview Candidate", { exact: true }),
        ).toBeVisible()
        await expect(page.locator("html")).toHaveClass(new RegExp(colorScheme))
        await page.screenshot({
          path: testInfo.outputPath("confirm.png"),
          fullPage: true,
        })
        await page.getByRole("button", { name: "Confirm", exact: true }).click()
        await expect(page.getByText("Connection: API reachable")).toBeVisible()
        await page
          .getByRole("button", { name: "Record a 3-second sample" })
          .click()
        await expect(page.getByText(/Test recording complete/)).toBeVisible()
        const start = page.waitForResponse("**/api/v1/candidate/session/start")
        await page
          .getByRole("button", { name: "Start interview", exact: true })
          .click()
        expect((await start).ok()).toBeTruthy()
        await expect(
          page.getByRole("heading", {
            name: "Interview question",
            exact: true,
          }),
        ).toBeVisible()
        const progress = page.getByRole("progressbar", {
          name: "Interview progress",
        })
        await expect(progress).toHaveAttribute("aria-valuenow", "0")
        await expect(progress).toHaveAttribute("aria-valuemax", "2")
        const timer = page.getByRole("timer", { name: "Time remaining" })
        await expect(timer).toHaveText(/^(9:\d{2}|10:00)$/)
        await expect(page.getByLabel("Question audio")).toBeVisible()
        await page
          .getByRole("button", { name: "Record answer", exact: true })
          .click()
        await expect(page.getByTestId("interview-phase")).toHaveAttribute(
          "data-state",
          "recording",
        )
        await page.waitForTimeout(1100)
        await page.getByRole("button", { name: "Stop recording" }).click()
        await expect(page.getByText("Recording ready to send.")).toBeVisible()
        // The live transcript of fake AI is the answer (issue #111).
        const voice = page.waitForResponse("**/answer/live")
        await page
          .getByRole("button", { name: "Send answer", exact: true })
          .click()
        expect((await voice).status()).toBe(200)
        await expect(progress).toHaveAttribute("aria-valuenow", "1")
        await expect(
          page.getByText("Describe a successful project, example 2.", {
            exact: true,
          }),
        ).toBeVisible()
        const next = (await (await voice).json()).next_turn
        let starts = 0
        page.on("request", (request) => {
          if (request.url().endsWith("/candidate/session/start")) starts++
        })
        for (let attempt = 0; attempt < 2; attempt++) {
          const current = page.waitForResponse(
            "**/candidate/session/current-turn",
          )
          await page.reload()
          const resumed = await (await current).json()
          expect(resumed.turn_id).toBe(next.turn_id)
          expect(resumed.ends_at).toBe(next.ends_at)
          await expect(page.getByText("1 / 2", { exact: true })).toBeVisible()
          await page.getByRole("button", { name: "Continue interview" }).click()
          await expect(
            page.getByText("Describe a successful project, example 2.", {
              exact: true,
            }),
          ).toBeVisible()
        }
        expect(starts).toBe(0)
        await page
          .getByRole("button", { name: "Text answer", exact: true })
          .click()
        await page
          .getByLabel("Type your answer")
          .fill(
            "I planned the work, tested each step and reviewed the outcome.",
          )
        await expect(
          page.getByRole("button", { name: "Text answer", exact: true }),
        ).toHaveAttribute("aria-pressed", "true")
        await expect(
          page.getByRole("button", { name: "Send answer", exact: true }),
        ).toBeEnabled()
        await page
          .getByLabel("Question audio")
          .evaluate((element: HTMLAudioElement) => element.pause())
        await expect(page.getByTestId("interview-phase")).toHaveAttribute(
          "data-state",
          "listening",
        )
        await page.screenshot({
          animations: "disabled",
          path: testInfo.outputPath("interview.png"),
          fullPage: true,
        })
        expect(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
        ).toBe(true)
        const answer = page.waitForResponse("**/answer/text")
        await page
          .getByRole("button", { name: "Send answer", exact: true })
          .click()
        expect((await answer).status()).toBe(200)
        await expect(
          page.getByRole("heading", { name: "Interview completed" }),
        ).toBeVisible()
        await expect(page.getByText("You can close this tab.")).toBeVisible()
        const session = await request.get(fixture.sessionUrl, {
          headers: fixture.headers,
        })
        expect(session.ok()).toBeTruthy()
        expect((await session.json()).status).toBe("completed")
        await page.reload()
        await expect(
          page.getByRole("heading", { name: "Interview completed" }),
        ).toBeVisible()
        await expect(
          page.getByRole("button", { name: "Start interview", exact: true }),
        ).toHaveCount(0)
        await expect(page.locator("html")).toHaveClass(new RegExp(colorScheme))
        await page.screenshot({
          path: testInfo.outputPath("complete.png"),
          fullPage: true,
        })
      })
    })
  }
}

test("Reopening the link in a new tab resumes the first question and plays its audio on Continue", async ({
  page,
  context,
  request,
}) => {
  const { path } = await createInterviewSession(request)
  await page.goto(path)
  await page.getByRole("button", { name: "Confirm", exact: true }).click()
  const start = page.waitForResponse("**/candidate/session/start")
  await page.getByRole("button", { name: "Continue using text" }).click()
  const first = await (await start).json()
  await page.close()

  const reopened = await context.newPage()
  const current = reopened.waitForResponse("**/candidate/session/current-turn")
  await reopened.goto(path)
  expect(await (await current).json()).toMatchObject({
    turn_id: first.turn_id,
    ends_at: first.ends_at,
  })
  await expect(reopened.getByText("0 / 1", { exact: true })).toBeVisible()
  await expect(reopened.getByLabel("Question audio")).toHaveCount(0)
  await reopened.getByRole("button", { name: "Continue interview" }).click()
  await expect(
    reopened.getByText(first.question_text, { exact: true }),
  ).toBeVisible()
  await expect
    .poll(() =>
      reopened
        .getByLabel("Question audio")
        .evaluate((audio: HTMLAudioElement) => audio.played.length),
    )
    .toBeGreaterThan(0)
})
