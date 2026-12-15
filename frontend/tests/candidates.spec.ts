import { readFile } from "node:fs/promises"
import { type APIRequestContext, expect, test } from "@playwright/test"

import { firstSuperuser, firstSuperuserPassword } from "./config"
import { createUser } from "./utils/api"
import { randomEmail, randomPassword } from "./utils/random"
import { logInUser, logOutUser } from "./utils/user"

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
  const positions: { id: string; title: string }[] = []
  for (let index = 0; index < 2; index++) {
    const response = await request.post(`${apiURL}/api/v1/job-positions/`, {
      headers,
      data: { title: `Candidate test ${crypto.randomUUID()}` },
    })
    expect(response.status()).toBe(201)
    positions.push(await response.json())
  }
  return { email, password, headers, positions }
}

test("HR creates, searches, edits and deletes a candidate", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const candidateEmail = randomEmail()
  await logInUser(page, hr.email, hr.password)
  await page.getByRole("link", { name: "Candidates", exact: true }).click()
  await expect(page).toHaveTitle("Candidates - AOI")
  await page.getByRole("button", { name: "Add candidate" }).click()
  const dialog = page.getByRole("dialog")
  await dialog
    .getByLabel("Full name", { exact: true })
    .fill("Candidate CRUD Test")
  await dialog.getByLabel("Email", { exact: true }).fill(candidateEmail)
  await dialog.getByLabel("Phone", { exact: true }).fill("0901234567")
  await dialog
    .getByLabel("Position", { exact: true })
    .selectOption(hr.positions[0].id)
  await dialog.getByRole("button", { name: "Save", exact: true }).click()
  await expect(dialog).not.toBeVisible()
  await page
    .getByRole("textbox", { name: "Search candidates" })
    .fill(candidateEmail.toUpperCase())
  await page.getByLabel("Filter by position").selectOption(hr.positions[0].id)
  await page.getByLabel("Filter by status").selectOption("new")
  const row = page.getByRole("row").filter({ hasText: candidateEmail })
  await expect(row).toBeVisible()
  await expect(row.getByText("New", { exact: true })).toBeVisible()
  await row.getByRole("button", { name: "View", exact: true }).click()
  await expect(dialog.getByText("No interview sessions yet.")).toBeVisible()
  await expect(dialog.getByText("0901234567", { exact: true })).toBeVisible()
  await dialog.getByRole("button", { name: "Done" }).click()
  await row.getByRole("button", { name: "Edit", exact: true }).click()
  await dialog.getByLabel("Full name", { exact: true }).fill("Edited Candidate")
  await dialog.getByLabel("Phone", { exact: true }).fill("")
  await dialog.getByRole("button", { name: "Save", exact: true }).click()
  await expect(dialog).not.toBeVisible()
  await expect(row.getByText("Edited Candidate")).toBeVisible()
  await row.getByRole("button", { name: "Delete", exact: true }).click()
  await dialog.getByRole("button", { name: "Cancel" }).click()
  await expect(row).toBeVisible()
  await row.getByRole("button", { name: "Delete", exact: true }).click()
  await dialog.getByRole("button", { name: "Delete", exact: true }).click()
  await expect(dialog).not.toBeVisible()
  await expect(row).not.toBeVisible()
  await expect(page.getByText("No candidates found.")).toBeVisible()
})

test("HR sees duplicate errors and can apply the same email to another position", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const email = randomEmail()
  const created = await request.post(`${apiURL}/api/v1/candidates/`, {
    headers: hr.headers,
    data: {
      full_name: "Original Candidate",
      email,
      job_position_id: hr.positions[0].id,
    },
  })
  expect(created.status()).toBe(201)
  await logInUser(page, hr.email, hr.password)
  await page.goto("/candidates")
  await page.getByRole("button", { name: "Add candidate" }).click()
  const dialog = page.getByRole("dialog")
  await dialog
    .getByLabel("Full name", { exact: true })
    .fill("Another Application")
  await dialog.getByLabel("Email", { exact: true }).fill(email.toUpperCase())
  await dialog
    .getByLabel("Position", { exact: true })
    .selectOption(hr.positions[0].id)
  await dialog.getByRole("button", { name: "Save", exact: true }).click()
  await expect(dialog.getByRole("alert")).toHaveText(
    "A candidate with this email already exists for this position",
  )
  await dialog
    .getByLabel("Position", { exact: true })
    .selectOption(hr.positions[1].id)
  await dialog.getByRole("button", { name: "Save", exact: true }).click()
  await expect(dialog).not.toBeVisible()
  await page.getByRole("textbox", { name: "Search candidates" }).fill(email)
  await expect(page.getByRole("row").filter({ hasText: email })).toHaveCount(2)
})

test("Admin can read candidate details and has no write controls", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const email = randomEmail()
  const created = await request.post(`${apiURL}/api/v1/candidates/`, {
    headers: hr.headers,
    data: {
      full_name: "Read Only Candidate",
      email,
      job_position_id: hr.positions[0].id,
    },
  })
  expect(created.status()).toBe(201)
  await logInUser(page, firstSuperuser, firstSuperuserPassword)
  await page.goto("/candidates")
  await page.getByRole("textbox", { name: "Search candidates" }).fill(email)
  const row = page.getByRole("row").filter({ hasText: email })
  await expect(row).toBeVisible()
  await expect(page.getByRole("button", { name: "Add candidate" })).toHaveCount(
    0,
  )
  await expect(row.getByRole("button", { name: "Edit" })).toHaveCount(0)
  await expect(row.getByRole("button", { name: "Delete" })).toHaveCount(0)
  await row.getByRole("button", { name: "View" }).click()
  await expect(
    page.getByRole("dialog").getByText("Read Only Candidate", { exact: true }),
  ).toBeVisible()
})

test("HR uploads and replaces a CV, Admin can only download it", async ({
  page,
  request,
}) => {
  const hr = await prepare(request)
  const email = randomEmail()
  const created = await request.post(`${apiURL}/api/v1/candidates/`, {
    headers: hr.headers,
    data: {
      full_name: "CV Candidate",
      email,
      job_position_id: hr.positions[0].id,
    },
  })
  expect(created.status()).toBe(201)
  const { id } = await created.json()
  const dialog = page.getByRole("dialog")
  const picker = dialog.locator('input[type="file"]')
  const pdf = {
    name: "resume.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.7 sample"),
  }
  // Minimal ZIP fixture containing [Content_Types].xml and word/document.xml.
  const docx = {
    name: "resume.docx",
    mimeType:
      "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    buffer: Buffer.from(
      "UEsDBBQAAAAAAPAbj12KTcHKBwAAAAcAAAATAAAAW0NvbnRlbnRfVHlwZXNdLnhtbDx0ZXN0Lz5QSwMEFAAAAAAA8BuPXYpNwcoHAAAABwAAABEAAAB3b3JkL2RvY3VtZW50LnhtbDx0ZXN0Lz5QSwECFAMUAAAAAADwG49dik3BygcAAAAHAAAAEwAAAAAAAAAAAAAAgAEAAAAAW0NvbnRlbnRfVHlwZXNdLnhtbFBLAQIUAxQAAAAAAPAbj12KTcHKBwAAAAcAAAARAAAAAAAAAAAAAACAATgAAAB3b3JkL2RvY3VtZW50LnhtbFBLBQYAAAAAAgACAIAAAABuAAAAAAA=",
      "base64",
    ),
  }
  async function openDetails() {
    await page.goto("/candidates")
    await page.getByRole("textbox", { name: "Search candidates" }).fill(email)
    await page
      .getByRole("row")
      .filter({ hasText: email })
      .getByRole("button", { name: "View" })
      .click()
  }
  async function checkDownload(file: typeof pdf) {
    const download = page.waitForEvent("download")
    await dialog.getByRole("button", { name: "Download CV" }).click()
    const result = await download
    expect(result.suggestedFilename()).toBe(
      `candidate-${id}.${file.name.split(".").pop()}`,
    )
    expect(await readFile(await result.path())).toEqual(file.buffer)
  }
  await logInUser(page, hr.email, hr.password)
  await openDetails()
  await expect(dialog.getByText("Not uploaded")).toBeVisible()
  for (const invalid of [
    { ...pdf, name: "bad.txt" },
    { ...pdf, buffer: Buffer.alloc(5 * 1024 * 1024 + 1) },
  ]) {
    await picker.setInputFiles(invalid)
    await expect(dialog.getByRole("alert")).toContainText("up to 5 MB")
  }
  await picker.setInputFiles(pdf)
  await dialog.getByRole("button", { name: "Confirm upload" }).click()
  await checkDownload(pdf)
  await picker.setInputFiles(docx)
  await dialog.getByRole("button", { name: "Cancel" }).click()
  await checkDownload(pdf)
  await picker.setInputFiles(docx)
  await dialog.getByRole("button", { name: "Confirm replacement" }).click()
  await checkDownload(docx)
  await page.reload()
  await openDetails()
  await expect(dialog.getByText("Available", { exact: true })).toBeVisible()
  await dialog.getByRole("button", { name: "Done" }).click()
  await logOutUser(page)
  await logInUser(page, firstSuperuser, firstSuperuserPassword)
  await openDetails()
  await checkDownload(docx)
  await expect(picker).toHaveCount(0)
  await expect(
    dialog.getByRole("button", { name: /Upload CV|Replace CV/ }),
  ).toHaveCount(0)
})
