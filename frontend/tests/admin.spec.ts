import { expect, type Page, test } from "@playwright/test"
import { firstSuperuser, firstSuperuserPassword } from "./config.ts"
import { createUser } from "./utils/api.ts"
import { randomEmail, randomPassword } from "./utils/random"
import { logInUser, logOutUser } from "./utils/user"

const chooseRole = async (page: Page, role: "Admin" | "HR") => {
  await page.getByTestId("role-select").click()
  await page.getByRole("option", { name: role, exact: true }).click()
}

test("Admin page is accessible and shows correct title", async ({ page }) => {
  await page.goto("/admin")
  await expect(page.getByRole("heading", { name: "Users" })).toBeVisible()
  await expect(page.getByText("Manage Admin and HR accounts")).toBeVisible()
})

test("Add User button is visible", async ({ page }) => {
  await page.goto("/admin")
  await expect(page.getByRole("button", { name: "Add User" })).toBeVisible()
})

test.describe("Admin user management", () => {
  test("Create a new user successfully", async ({ page }) => {
    await page.goto("/admin")

    const email = randomEmail()
    const password = randomPassword()
    const fullName = "Test User Admin"

    await page.getByRole("button", { name: "Add User" }).click()

    await page.getByPlaceholder("Email").fill(email)
    await page.getByPlaceholder("Full name").fill(fullName)
    await page.getByPlaceholder("Password").first().fill(password)
    await page.getByPlaceholder("Password").last().fill(password)

    await page.getByRole("button", { name: "Save" }).click()

    await expect(page.getByText("User created successfully")).toBeVisible()

    await expect(page.getByRole("dialog")).not.toBeVisible()

    const userRow = page.getByRole("row").filter({ hasText: email })
    await expect(userRow).toBeVisible()
  })

  test("Create an Admin", async ({ page }) => {
    await page.goto("/admin")

    const email = randomEmail()
    const password = randomPassword()

    await page.getByRole("button", { name: "Add User" }).click()

    await page.getByPlaceholder("Email").fill(email)
    await page.getByPlaceholder("Full name").fill("New Admin")
    await page.getByPlaceholder("Password").first().fill(password)
    await page.getByPlaceholder("Password").last().fill(password)
    await chooseRole(page, "Admin")

    await page.getByRole("button", { name: "Save" }).click()

    await expect(page.getByText("User created successfully")).toBeVisible()

    await expect(page.getByRole("dialog")).not.toBeVisible()

    const userRow = page.getByRole("row").filter({ hasText: email })
    await expect(userRow.getByText("Admin", { exact: true })).toBeVisible()
  })

  test("A new account is HR by default", async ({ page }) => {
    await page.goto("/admin")

    const email = randomEmail()
    const password = randomPassword()

    await page.getByRole("button", { name: "Add User" }).click()
    await page.getByPlaceholder("Email").fill(email)
    await page.getByPlaceholder("Full name").fill("New HR")
    await page.getByPlaceholder("Password").first().fill(password)
    await page.getByPlaceholder("Password").last().fill(password)
    await page.getByRole("button", { name: "Save" }).click()

    await expect(page.getByText("User created successfully")).toBeVisible()
    const userRow = page.getByRole("row").filter({ hasText: email })
    await expect(userRow.getByText("HR", { exact: true })).toBeVisible()
  })

  test("An email already in use is refused", async ({ page }) => {
    const email = randomEmail()
    await createUser({ email, password: randomPassword() })
    const password = randomPassword()

    await page.goto("/admin")
    await page.getByRole("button", { name: "Add User" }).click()
    await page.getByPlaceholder("Email").fill(email.toUpperCase())
    await page.getByPlaceholder("Full name").fill("Someone Else")
    await page.getByPlaceholder("Password").first().fill(password)
    await page.getByPlaceholder("Password").last().fill(password)
    await page.getByRole("button", { name: "Save" }).click()

    await expect(
      page.getByText("An active account already uses this email"),
    ).toBeVisible()
    await expect(page.getByRole("dialog")).toBeVisible()
  })

  test("Full name is required", async ({ page }) => {
    await page.goto("/admin")

    const password = randomPassword()
    await page.getByRole("button", { name: "Add User" }).click()
    await page.getByPlaceholder("Email").fill(randomEmail())
    await page.getByPlaceholder("Password").first().fill(password)
    await page.getByPlaceholder("Password").last().fill(password)
    await page.getByRole("button", { name: "Save" }).click()

    await expect(page.getByText("Full name is required")).toBeVisible()
  })

  test("Edit a user successfully", async ({ page }) => {
    await page.goto("/admin")

    const email = randomEmail()
    const password = randomPassword()
    const originalName = "Original Name"
    const updatedName = "Updated Name"

    await page.getByRole("button", { name: "Add User" }).click()
    await page.getByPlaceholder("Email").fill(email)
    await page.getByPlaceholder("Full name").fill(originalName)
    await page.getByPlaceholder("Password").first().fill(password)
    await page.getByPlaceholder("Password").last().fill(password)
    await page.getByRole("button", { name: "Save" }).click()

    await expect(page.getByText("User created successfully")).toBeVisible()
    await expect(page.getByRole("dialog")).not.toBeVisible()

    const userRow = page.getByRole("row").filter({ hasText: email })
    await userRow.getByRole("button").click()

    await page.getByRole("menuitem", { name: "Edit User" }).click()

    // The email is shown but cannot be edited
    await expect(page.getByRole("dialog").getByText(email)).toBeVisible()
    await expect(page.getByPlaceholder("Email")).toHaveCount(0)

    await page.getByPlaceholder("Full name").fill(updatedName)
    await chooseRole(page, "Admin")
    await page.getByRole("button", { name: "Save" }).click()

    await expect(page.getByText("User updated successfully")).toBeVisible()
    await expect(page.getByText(updatedName)).toBeVisible()
    await expect(
      page
        .getByRole("row")
        .filter({ hasText: email })
        .getByText("Admin", { exact: true }),
    ).toBeVisible()
  })

  test("Admin resets a password", async ({ page }) => {
    const email = randomEmail()
    await createUser({ email, password: randomPassword() })
    const newPassword = randomPassword()

    await page.goto("/admin")
    const userRow = page.getByRole("row").filter({ hasText: email })
    await userRow.getByRole("button").click()
    await page.getByRole("menuitem", { name: "Edit User" }).click()
    await page.getByPlaceholder("Password").first().fill(newPassword)
    await page.getByPlaceholder("Password").last().fill(newPassword)
    await page.getByRole("button", { name: "Save" }).click()
    await expect(page.getByText("User updated successfully")).toBeVisible()

    await logOutUser(page)
    await logInUser(page, email, newPassword)
  })

  test("Cancel, deactivate and restore an account", async ({ page }) => {
    const email = randomEmail()
    await createUser({ email, password: randomPassword() })
    await page.goto("/admin")
    const row = page.getByRole("row").filter({ hasText: email })
    const actions = row.getByRole("button")
    const deactivate = page.getByRole("menuitem", {
      name: "Deactivate Account",
    })
    await actions.click()
    await deactivate.click()
    await expect(page.getByRole("dialog")).toContainText(email)
    await page.getByRole("button", { name: "Cancel" }).click()
    await expect(row.getByText("Active", { exact: true })).toBeVisible()
    await actions.click()
    await deactivate.click()
    await page.getByRole("button", { name: "Deactivate", exact: true }).click()
    await expect(page.getByText("Account deactivated")).toBeVisible()
    await expect(row.getByText("Deactivated")).toBeVisible()
    await page.reload()
    await actions.click()
    await expect(page.getByRole("menuitem", { name: "Edit User" })).toHaveCount(
      0,
    )
    await page.getByRole("menuitem", { name: "Restore Account" }).click()
    await page.getByRole("button", { name: "Restore", exact: true }).click()
    await expect(page.getByText("Account restored")).toBeVisible()
    await expect(row.getByText("Active", { exact: true })).toBeVisible()
  })

  test("Cannot restore an account after email reuse", async ({ page }) => {
    const email = randomEmail()
    await createUser({ email, password: randomPassword() })
    await page.goto("/admin")
    const row = page.getByRole("row").filter({ hasText: email })
    await row.getByRole("button").click()
    await page.getByRole("menuitem", { name: "Deactivate Account" }).click()
    await page.getByRole("button", { name: "Deactivate", exact: true }).click()
    await expect(row.getByText("Deactivated")).toBeVisible()
    await createUser({ email, password: randomPassword() })
    await row.getByRole("button").click()
    await page.getByRole("menuitem", { name: "Restore Account" }).click()
    await page.getByRole("button", { name: "Restore", exact: true }).click()
    await expect(
      page.getByText("An active account already uses this email"),
    ).toBeVisible()
    await expect(row.filter({ hasText: "Deactivated" })).toBeVisible()
  })

  test("Cancel user creation", async ({ page }) => {
    await page.goto("/admin")

    await page.getByRole("button", { name: "Add User" }).click()
    await page.getByPlaceholder("Email").fill("test@example.com")

    await page.getByRole("button", { name: "Cancel" }).click()

    await expect(page.getByRole("dialog")).not.toBeVisible()
  })

  test("Email is required and must be valid", async ({ page }) => {
    await page.goto("/admin")

    await page.getByRole("button", { name: "Add User" }).click()

    await page.getByPlaceholder("Email").fill("invalid-email")
    await page.getByPlaceholder("Email").blur()

    await expect(page.getByText("Invalid email address")).toBeVisible()
  })

  test("Password must be at least 8 characters", async ({ page }) => {
    await page.goto("/admin")

    await page.getByRole("button", { name: "Add User" }).click()

    await page.getByPlaceholder("Email").fill(randomEmail())
    await page.getByPlaceholder("Full name").fill("Short Password")
    await page.getByPlaceholder("Password").first().fill("short")
    await page.getByPlaceholder("Password").last().fill("short")
    await page.getByRole("button", { name: "Save" }).click()

    await expect(
      page.getByText("Password must be at least 8 characters"),
    ).toBeVisible()
  })

  test("Passwords must match", async ({ page }) => {
    await page.goto("/admin")

    await page.getByRole("button", { name: "Add User" }).click()

    await page.getByPlaceholder("Email").fill(randomEmail())
    await page.getByPlaceholder("Password").first().fill(randomPassword())
    await page.getByPlaceholder("Password").last().fill("different12345")
    await page.getByPlaceholder("Password").last().blur()

    await expect(page.getByText("The passwords don't match")).toBeVisible()
  })
})

test.describe("Admin page access control", () => {
  test.use({ storageState: { cookies: [], origins: [] } })

  test("Admin cannot deactivate their own account", async ({ page }) => {
    const email = randomEmail()
    const password = randomPassword()
    await createUser({ email, password, role: "admin" })
    await logInUser(page, email, password)
    await page.goto("/admin")
    const ownRow = page.getByRole("row").filter({ hasText: email })
    await expect(ownRow).toBeVisible()
    await expect(
      ownRow.getByRole("button", { name: `Actions for ${email}` }),
    ).toHaveCount(0)
  })

  test("HR cannot access admin page", async ({ page }) => {
    const email = randomEmail()
    const password = randomPassword()

    await createUser({ email, password })
    await logInUser(page, email, password)

    await page.goto("/admin")

    await expect(page.getByRole("heading", { name: "Users" })).not.toBeVisible()
    await expect(page).not.toHaveURL(/\/admin/)
  })

  test("Admin can access admin page", async ({ page }) => {
    await logInUser(page, firstSuperuser, firstSuperuserPassword)

    await page.goto("/admin")

    await expect(page.getByRole("heading", { name: "Users" })).toBeVisible()
  })
})
