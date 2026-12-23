import { type APIRequestContext, expect, test } from "@playwright/test"

import { firstSuperuser, firstSuperuserPassword } from "./config"
import { createUser } from "./utils/api"
import { randomEmail, randomPassword } from "./utils/random"
import { logInUser } from "./utils/user"

test.use({ storageState: { cookies: [], origins: [] } })
const apiURL = process.env.VITE_API_URL ?? "http://localhost:8000"

async function prepare(request: APIRequestContext) {
  const email = randomEmail()
  const password = randomPassword()
  await createUser({ email, password, role: "hr" })
  const login = await request.post(`${apiURL}/api/v1/auth/login`, {
    form: { username: email, password },
  })
  expect(login.ok()).toBeTruthy()
  const headers = {
    Authorization: `Bearer ${(await login.json()).access_token}`,
  }
  const title = `Question position ${crypto.randomUUID()}`
  const response = await request.post(`${apiURL}/api/v1/job-positions/`, {
    headers,
    data: { title },
  })
  expect(response.status()).toBe(201)
  const position = (await response.json()) as { id: string; title: string }
  return { email, password, headers, position }
}

test("HR creates, filters, edits, archives and deletes questions", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const content = `Explain isolation ${crypto.randomUUID()}`
  await logInUser(page, hr.email, hr.password)
  await page.getByRole("link", { name: "Question Bank", exact: true }).click()
  await expect(page).toHaveTitle("Question Bank - AOI")
  await page.getByRole("button", { name: "Add question" }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByLabel("Content", { exact: true }).fill(content)
  await dialog.getByLabel("Skill", { exact: true }).fill("PostgreSQL")
  await dialog.getByLabel("Difficulty", { exact: true }).selectOption("hard")
  await dialog
    .getByLabel("Criteria", { exact: true })
    .fill("Explain isolation levels\nGive an example")
  await dialog
    .getByLabel("Position", { exact: true })
    .selectOption(hr.position.id)
  await dialog.getByRole("button", { name: "Save", exact: true }).click()
  await expect(dialog).not.toBeVisible()
  await page.getByLabel("Search questions").fill(content.toUpperCase())
  await page.getByLabel("Filter by skill").fill("POSTGRESQL")
  await page.getByLabel("Filter by position").selectOption(hr.position.id)
  await page.getByLabel("Filter by difficulty").selectOption("hard")
  await page.getByLabel("Filter by status").selectOption("active")
  await page.getByLabel("Filter by source").selectOption("manual")
  const row = page.getByRole("row").filter({ hasText: content })
  await expect(row).toBeVisible()
  await row.getByRole("button", { name: "View", exact: true }).click()
  await expect(
    dialog.getByText("Explain isolation levels\nGive an example"),
  ).toBeVisible()
  await dialog.getByRole("button", { name: "Done" }).click()
  await row.getByRole("button", { name: "Edit", exact: true }).click()
  await dialog.getByLabel("Status", { exact: true }).selectOption("archived")
  await dialog.getByLabel("Position", { exact: true }).selectOption("")
  await dialog.getByRole("button", { name: "Save", exact: true }).click()
  await expect(dialog).not.toBeVisible()
  await expect(row).not.toBeVisible()
  await page.getByLabel("Filter by position").selectOption("shared")
  await page.getByLabel("Filter by status").selectOption("archived")
  await expect(row.getByText("Archived", { exact: true })).toBeVisible()
  await expect(row.getByText("Shared", { exact: true })).toBeVisible()
  await row.getByRole("button", { name: "Delete", exact: true }).click()
  await dialog.getByRole("button", { name: "Cancel" }).click()
  await expect(row).toBeVisible()
  await row.getByRole("button", { name: "Delete", exact: true }).click()
  await dialog.getByRole("button", { name: "Delete", exact: true }).click()
  await expect(dialog).not.toBeVisible()
  await expect(page.getByText("No questions found.")).toBeVisible()
})

test("HR sees the in-use error and can retry deletion", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const content = `Protected question ${crypto.randomUUID()}`
  const created = await request.post(`${apiURL}/api/v1/questions/`, {
    headers: hr.headers,
    data: { content, skill: "SQL", difficulty: "easy" },
  })
  expect(created.status()).toBe(201)
  const question = await created.json()
  await logInUser(page, hr.email, hr.password)
  await page.goto("/questions")
  await page.getByLabel("Search questions").fill(content)
  const row = page.getByRole("row").filter({ hasText: content })
  // Session configuration is implemented in #18. The backend matrix tests real
  // session links; this response isolates the UI's error/retry behavior.
  const url = `**/api/v1/questions/${question.id}`
  await page.route(url, async (route) => {
    if (route.request().method() === "DELETE") {
      await route.fulfill({
        status: 409,
        json: {
          detail: {
            code: "QUESTION_IN_USE",
            message:
              "Question belongs to a draft, open or in-progress interview",
          },
        },
      })
    } else await route.continue()
  })
  await row.getByRole("button", { name: "Delete", exact: true }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByRole("button", { name: "Delete", exact: true }).click()
  await expect(dialog.getByRole("alert")).toHaveText(
    "Question belongs to a draft, open or in-progress interview",
  )
  expect(
    (
      await request.get(`${apiURL}/api/v1/questions/${question.id}`, {
        headers: hr.headers,
      })
    ).status(),
  ).toBe(200)
  await page.unroute(url)
  await dialog.getByRole("button", { name: "Delete", exact: true }).click()
  await expect(dialog).not.toBeVisible()
  await expect(row).not.toBeVisible()
})

test("Admin reads question details without write controls", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const content = `Admin question ${crypto.randomUUID()}`
  expect(
    (
      await request.post(`${apiURL}/api/v1/questions/`, {
        headers: hr.headers,
        data: {
          content,
          skill: "Python",
          difficulty: "medium",
          criteria: "A detailed explanation",
        },
      })
    ).status(),
  ).toBe(201)
  await logInUser(page, firstSuperuser, firstSuperuserPassword)
  await page.goto("/questions")
  await page.getByLabel("Search questions").fill(content)
  const row = page.getByRole("row").filter({ hasText: content })
  await expect(row).toBeVisible()
  await expect(page.getByRole("button", { name: "Add question" })).toHaveCount(
    0,
  )
  await expect(row.getByRole("button", { name: "Edit" })).toHaveCount(0)
  await expect(row.getByRole("button", { name: "Delete" })).toHaveCount(0)
  await row.getByRole("button", { name: "View" }).click()
  await expect(
    page.getByRole("dialog").getByText("A detailed explanation"),
  ).toBeVisible()
})

test("Question pagination and filter changes keep the page in range", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const prefix = `Pagination ${crypto.randomUUID()}`
  for (let index = 0; index < 51; index++) {
    expect(
      (
        await request.post(`${apiURL}/api/v1/questions/`, {
          headers: hr.headers,
          data: {
            content: `${prefix} ${index}`,
            skill: index === 0 ? "Unique skill" : "SQL",
            difficulty: "easy",
          },
        })
      ).status(),
    ).toBe(201)
  }
  await logInUser(page, hr.email, hr.password)
  await page.goto("/questions")
  await page.getByLabel("Search questions").fill(prefix)
  await expect(page.getByText("51 questions · Page 1 of 2")).toBeVisible()
  await page.getByRole("button", { name: "Next", exact: true }).click()
  await expect(page.getByText("51 questions · Page 2 of 2")).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Next", exact: true }),
  ).toBeDisabled()
  await page.getByLabel("Filter by skill").fill("Unique skill")
  await expect(page.getByText("1 questions · Page 1 of 1")).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Previous", exact: true }),
  ).toBeDisabled()
})

test("Long question content stays inside mobile dialogs", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const prefix = `Mobile ${crypto.randomUUID()}`
  const content = `${prefix} ${"LongWord".repeat(100)}`
  expect(
    (
      await request.post(`${apiURL}/api/v1/questions/`, {
        headers: hr.headers,
        data: {
          content,
          skill: "SQL",
          difficulty: "easy",
          criteria: "Criteria".repeat(100),
        },
      })
    ).status(),
  ).toBe(201)
  await page.setViewportSize({ width: 390, height: 844 })
  await logInUser(page, hr.email, hr.password)
  await page.goto("/questions")
  await page.getByLabel("Search questions").fill(prefix)
  const row = page.getByRole("row").filter({ hasText: prefix })
  await expect(row).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  )
  await row.getByRole("button", { name: "View", exact: true }).click()
  const dialog = page.getByRole("dialog")
  await expect(dialog.getByText(content, { exact: true })).toBeVisible()
  expect(
    await dialog.evaluate(
      (element) => element.scrollWidth <= element.clientWidth,
    ),
  ).toBe(true)
  await dialog.getByRole("button", { name: "Done" }).click()
  await row.getByRole("button", { name: "Delete", exact: true }).click()
  await expect(dialog.getByText(content, { exact: true })).toBeVisible()
  expect(
    await dialog.evaluate(
      (element) => element.scrollWidth <= element.clientWidth,
    ),
  ).toBe(true)
  await dialog.getByRole("button", { name: "Cancel" }).click()
})
