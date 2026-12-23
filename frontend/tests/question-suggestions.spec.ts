import { type APIRequestContext, expect, test } from "@playwright/test"

import { firstSuperuser, firstSuperuserPassword } from "./config"
import { createUser } from "./utils/api"
import { randomEmail, randomPassword } from "./utils/random"
import { logInUser } from "./utils/user"

test.use({ storageState: { cookies: [], origins: [] } })
const apiURL = process.env.VITE_API_URL ?? "http://localhost:8000"

async function prepare(
  request: APIRequestContext,
  description = "Build PostgreSQL services",
) {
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
  const response = await request.post(`${apiURL}/api/v1/job-positions/`, {
    headers,
    data: { title: `AI position ${crypto.randomUUID()}`, description },
  })
  expect(response.status()).toBe(201)
  const position = (await response.json()) as { id: string; title: string }
  return { email, password, headers, position }
}

test("HR generates drafts, edits, approves and soft deletes suggestions", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  await logInUser(page, hr.email, hr.password)
  await page.goto("/questions")
  await page.getByRole("button", { name: "Generate AI questions" }).click()
  const dialog = page.getByRole("dialog")
  await dialog
    .getByLabel("Position", { exact: true })
    .selectOption(hr.position.id)
  await dialog.getByLabel("Number of questions").fill("3")
  await dialog.getByLabel("Skill (optional)").fill("PostgreSQL")
  await dialog.getByLabel("Difficulty (optional)").selectOption("hard")
  await dialog
    .getByRole("button", { name: "Generate questions", exact: true })
    .click()
  await expect(dialog).not.toBeVisible()
  await expect(page.getByLabel("Filter by position")).toHaveValue(
    hr.position.id,
  )
  await expect(page.getByLabel("Filter by source")).toHaveValue("ai")
  await expect(page.getByLabel("Filter by status")).toHaveValue("draft")
  const rows = page.getByRole("row").filter({ hasText: "PostgreSQL" })
  await expect(rows).toHaveCount(3)
  await page.screenshot({
    path: "test-results/aoi17-drafts-desktop.png",
    animations: "disabled",
  })
  await rows.first().getByRole("button", { name: "Edit", exact: true }).click()
  const content = `Reviewed question ${crypto.randomUUID()}`
  await dialog.getByLabel("Content", { exact: true }).fill(content)
  await dialog.getByRole("button", { name: "Save", exact: true }).click()
  await expect(dialog).not.toBeVisible()
  const edited = page.getByRole("row").filter({ hasText: content })
  await edited.getByRole("button", { name: "Approve", exact: true }).click()
  await expect(dialog.getByText(content, { exact: true })).toBeVisible()
  await dialog.getByRole("button", { name: "Approve", exact: true }).click()
  await expect(dialog).not.toBeVisible()
  await expect(edited).not.toBeVisible()
  await page.getByLabel("Filter by status").selectOption("active")
  await expect(edited.getByText("Active", { exact: true })).toBeVisible()
  await expect(edited.getByText("AI", { exact: true })).toBeVisible()
  await expect(
    edited.getByRole("button", { name: "Approve", exact: true }),
  ).toHaveCount(0)
  await page.getByLabel("Filter by status").selectOption("draft")
  await rows
    .first()
    .getByRole("button", { name: "Delete", exact: true })
    .click()
  await dialog.getByRole("button", { name: "Delete", exact: true }).click()
  await expect(dialog).not.toBeVisible()
  await expect(rows).toHaveCount(1)
})

test("HR replaces drafts for the selected position and keeps approved questions", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const api = `${apiURL}/api/v1/questions`
  const headers = hr.headers
  const generated = await request.post(`${api}/ai-suggestions`, {
    headers,
    data: { job_position_id: hr.position.id, count: 2, skill: "OriginalSkill" },
  })
  expect(generated.status()).toBe(201)
  const [approved] = await generated.json()
  expect(
    (await request.post(`${api}/${approved.id}/approve`, { headers })).status(),
  ).toBe(200)
  await logInUser(page, hr.email, hr.password)
  await page.goto("/questions")
  await page.getByRole("button", { name: "Generate AI questions" }).click()
  const dialog = page.getByRole("dialog")
  const position = dialog.getByLabel("Position", { exact: true })
  const replace = dialog.getByRole("checkbox", {
    name: "Replace existing AI drafts",
  })
  await position.selectOption(hr.position.id)
  await expect(replace).not.toBeChecked()
  await replace.check()
  await expect(dialog.getByText(/including edited drafts/)).toBeVisible()
  await position.selectOption("")
  await expect(replace).not.toBeChecked()
  await position.selectOption(hr.position.id)
  await expect(replace).not.toBeChecked()
  await replace.check()
  await dialog.getByLabel("Number of questions").fill("2")
  await dialog.getByLabel("Skill (optional)").fill("NewSkill")
  await dialog.getByRole("button", { name: "Regenerate questions" }).click()
  await expect(dialog).not.toBeVisible()
  await expect(page.getByLabel("Filter by position")).toHaveValue(
    hr.position.id,
  )
  await expect(page.getByLabel("Filter by status")).toHaveValue("draft")
  const rows = page.getByRole("row")
  await expect(rows.filter({ hasText: "NewSkill" })).toHaveCount(2)
  await expect(rows.filter({ hasText: "OriginalSkill" })).toHaveCount(0)
  await page.getByLabel("Filter by status").selectOption("active")
  await expect(rows.filter({ hasText: "OriginalSkill" })).toHaveCount(1)
})

test("generation shows pending, keeps input after an AI error and retries", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  await logInUser(page, hr.email, hr.password)
  await page.goto("/questions")
  let release: () => void = () => {}
  const gate = new Promise<void>((resolve) => {
    release = resolve
  })
  const url = "**/api/v1/questions/ai-suggestions"
  await page.route(url, async (route) => {
    await gate
    await route.fulfill({
      status: 502,
      json: {
        detail: {
          code: "AI_UNAVAILABLE",
          message: "Unable to generate questions. Please try again",
        },
      },
    })
  })
  await page.getByRole("button", { name: "Generate AI questions" }).click()
  const dialog = page.getByRole("dialog")
  await dialog
    .getByLabel("Position", { exact: true })
    .selectOption(hr.position.id)
  await dialog.getByLabel("Number of questions").fill("2")
  const replace = dialog.getByRole("checkbox", {
    name: "Replace existing AI drafts",
  })
  await replace.check()
  await dialog
    .getByRole("button", { name: "Regenerate questions", exact: true })
    .click()
  try {
    await expect(
      dialog.getByRole("button", { name: "Generating...", exact: true }),
    ).toBeDisabled()
    await expect(dialog.getByRole("button", { name: "Cancel" })).toBeDisabled()
    await expect(replace).toBeDisabled()
    await page.keyboard.press("Escape")
    await expect(dialog).toBeVisible()
  } finally {
    release()
  }
  await expect(dialog.getByRole("alert")).toContainText("Please try again")
  await expect(dialog.getByLabel("Number of questions")).toHaveValue("2")
  await expect(dialog.getByLabel("Position", { exact: true })).toHaveValue(
    hr.position.id,
  )
  await expect(replace).toBeChecked()
  await page.unroute(url)
  await dialog
    .getByRole("button", { name: "Regenerate questions", exact: true })
    .click()
  await expect(dialog).not.toBeVisible()
  await expect(
    page.getByRole("row").filter({ hasText: "Fake question" }),
  ).toHaveCount(2)
})

test("empty JD can be fixed and the generation retried", async ({
  page,
  request,
}) => {
  const hr = await prepare(request, "")
  await logInUser(page, hr.email, hr.password)
  await page.goto("/questions")
  await page.getByRole("button", { name: "Generate AI questions" }).click()
  const dialog = page.getByRole("dialog")
  await dialog
    .getByLabel("Position", { exact: true })
    .selectOption(hr.position.id)
  await dialog
    .getByRole("button", { name: "Generate questions", exact: true })
    .click()
  await expect(dialog.getByRole("alert")).toContainText("Add a job description")
  const response = await request.patch(
    `${apiURL}/api/v1/job-positions/${hr.position.id}`,
    {
      headers: hr.headers,
      data: { description: "Build PostgreSQL services" },
    },
  )
  expect(response.ok()).toBeTruthy()
  await dialog
    .getByRole("button", { name: "Generate questions", exact: true })
    .click()
  await expect(dialog).not.toBeVisible()
  await expect(
    page.getByRole("row").filter({ hasText: "Fake question" }),
  ).toHaveCount(5)
})

test("approval shows a status conflict and lets HR close the dialog", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const generated = await request.post(
    `${apiURL}/api/v1/questions/ai-suggestions`,
    {
      headers: hr.headers,
      data: { job_position_id: hr.position.id, count: 1 },
    },
  )
  expect(generated.status()).toBe(201)
  const [question] = await generated.json()
  await logInUser(page, hr.email, hr.password)
  await page.goto("/questions")
  await page.getByLabel("Filter by position").selectOption(hr.position.id)
  await page
    .getByRole("row")
    .filter({ hasText: question.content })
    .getByRole("button", { name: "Approve", exact: true })
    .click()
  // Another HR approves after this page loaded the draft.
  const approved = await request.post(
    `${apiURL}/api/v1/questions/${question.id}/approve`,
    { headers: hr.headers },
  )
  expect(approved.status()).toBe(200)
  const dialog = page.getByRole("dialog")
  await dialog.getByRole("button", { name: "Approve", exact: true }).click()
  await expect(dialog.getByRole("alert")).toContainText(
    "Only draft questions can be approved",
  )
  await dialog.getByRole("button", { name: "Cancel" }).click()
  await expect(dialog).not.toBeVisible()
  await expect(
    page
      .getByRole("row")
      .filter({ hasText: question.content })
      .getByText("Active", { exact: true }),
  ).toBeVisible()
})

test("Admin reads AI drafts without generation or approval controls", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const generated = await request.post(
    `${apiURL}/api/v1/questions/ai-suggestions`,
    {
      headers: hr.headers,
      data: { job_position_id: hr.position.id, count: 1 },
    },
  )
  expect(generated.status()).toBe(201)
  await logInUser(page, firstSuperuser, firstSuperuserPassword)
  await page.goto("/questions")
  await page.getByLabel("Filter by position").selectOption(hr.position.id)
  const row = page.getByRole("row").filter({ hasText: "Fake question" })
  await expect(row.getByText("Draft", { exact: true })).toBeVisible()
  for (const name of [
    "Generate AI questions",
    "Add question",
    "Approve",
    "Edit",
    "Delete",
  ]) {
    await expect(page.getByRole("button", { name, exact: true })).toHaveCount(0)
  }
})

test("mobile generation and long approval dialogs fit the viewport", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const content = "Review".repeat(100)
  const response = await request.post(`${apiURL}/api/v1/questions/`, {
    headers: hr.headers,
    data: {
      content,
      skill: "SQL",
      difficulty: "hard",
      status: "draft",
      job_position_id: hr.position.id,
    },
  })
  expect(response.status()).toBe(201)
  await page.setViewportSize({ width: 390, height: 844 })
  await logInUser(page, hr.email, hr.password)
  await page.goto("/questions")
  await page.getByRole("button", { name: "Generate AI questions" }).click()
  const dialog = page.getByRole("dialog")
  await expect(
    dialog.getByRole("button", { name: "Generate questions", exact: true }),
  ).toBeDisabled()
  await expect(dialog).toBeVisible()
  await dialog
    .getByLabel("Position", { exact: true })
    .selectOption(hr.position.id)
  await dialog
    .getByRole("checkbox", { name: "Replace existing AI drafts" })
    .check()
  await expect(
    dialog.getByRole("button", { name: "Regenerate questions" }),
  ).toBeEnabled()
  expect(
    await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth),
  ).toBeTruthy()
  await page.screenshot({
    path: "test-results/aoi17-generate-mobile.png",
    animations: "disabled",
  })
  await dialog.getByRole("button", { name: "Cancel" }).click()
  await page.getByLabel("Filter by position").selectOption(hr.position.id)
  await page
    .getByRole("row")
    .filter({ hasText: content })
    .getByRole("button", { name: "Approve", exact: true })
    .click()
  await expect(dialog.getByText(content, { exact: true })).toBeVisible()
  expect(
    await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth),
  ).toBeTruthy()
  await page.screenshot({
    path: "test-results/aoi17-approve-mobile.png",
    animations: "disabled",
  })
  await page.screenshot({ path: "test-results/aoi17-approve-mobile.png" })
  await dialog.getByRole("button", { name: "Cancel" }).click()
})
