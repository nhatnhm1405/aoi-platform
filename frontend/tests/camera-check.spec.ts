import { expect, type Page, test } from "@playwright/test"

const origin = new URL(
  process.env.PLAYWRIGHT_BASE_URL ?? "http://localhost:5173",
).origin
// Avoid overlapping camera sessions on the same fake capture device.
test.describe.configure({ mode: "default" })
test.use({
  storageState: { cookies: [], origins: [] },
  permissions: ["microphone", "camera"],
  channel: "chromium",
  launchOptions: {
    args: [
      "--use-fake-device-for-media-stream",
      `--unsafely-treat-insecure-origin-as-secure=${origin}`,
    ],
  },
})

async function openCheck(page: Page, required: boolean | null = true) {
  const session = { require_camera: required, starts: 0 }
  await page.route("**/api/v1/candidate/session", (route) =>
    route.fulfill({
      json: {
        access_state: "ready",
        candidate: {
          full_name: "Camera Candidate",
          email: "camera@example.com",
        },
        job_position: { title: "Developer" },
        require_camera: session.require_camera,
        server_time: new Date().toISOString(),
      },
    }),
  )
  await page.route("**/api/v1/candidate/session/start", (route) => {
    session.starts++
    return route.fulfill({
      json: {
        turn_id: "turn-1",
        turn_no: 1,
        is_follow_up: false,
        question_text: "Describe a challenging project.",
        progress: { answered_base: 0, question_count: 1 },
        server_time: new Date().toISOString(),
        ends_at: new Date(Date.now() + 600_000).toISOString(),
        remaining_seconds: 600,
      },
    })
  })
  await page.addInitScript(() => {
    const spy = {
      requests: [] as MediaStreamConstraints[],
      tracks: [] as MediaStreamTrack[],
      recordedVideoCounts: [] as number[],
    }
    Object.assign(window, { cameraSpy: spy })
    const acquire = navigator.mediaDevices.getUserMedia.bind(
      navigator.mediaDevices,
    )
    navigator.mediaDevices.getUserMedia = async (constraints) => {
      if (constraints?.video) spy.requests.push(constraints)
      const stream = await acquire(constraints)
      spy.tracks.push(...stream.getVideoTracks())
      return stream
    }
    window.MediaRecorder = class extends MediaRecorder {
      constructor(stream: MediaStream, options?: MediaRecorderOptions) {
        spy.recordedVideoCounts.push(stream.getVideoTracks().length)
        super(stream, options)
      }
    }
  })
  await page.goto("/join/camera-test")
  await page.getByRole("button", { name: "Confirm", exact: true }).click()
  await expect(page.getByText("Connection: Ready")).toBeVisible()
  expect(await page.evaluate("window.cameraSpy.requests")).toEqual([])
  return session
}

async function enable(page: Page) {
  await page.getByRole("button", { name: "Enable camera" }).click()
  await expect(page.locator("video")).toHaveJSProperty("readyState", 4)
  expect(await page.evaluate("window.cameraSpy.requests")).toEqual([
    { video: true, audio: false },
  ])
}

async function expectStopped(page: Page) {
  await expect
    .poll(() => page.evaluate("window.cameraSpy.tracks.map(t => t.readyState)"))
    .toEqual(["ended"])
}

for (const required of [false, null]) {
  test(`No preview or camera access when require_camera is ${required}`, async ({
    page,
  }) => {
    await openCheck(page, required)
    await expect(
      page.getByRole("heading", { name: "Microphone check" }),
    ).toBeVisible()
    await expect(page.getByRole("region", { name: "Camera" })).toHaveCount(0)
    await page.getByText("Continue using text").click()
    await expect(
      page.getByRole("heading", { name: "Interview question" }),
    ).toBeVisible()
    expect(await page.evaluate("window.cameraSpy.requests")).toEqual([])
  })
}

test("Preview stays local, fits mobile and stops when voice interview starts", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const uploads: string[] = []
  page.on("request", (request) => {
    if (
      request.postDataBuffer()?.length ||
      request.headers()["content-type"]?.includes("video/")
    )
      uploads.push(request.url())
  })
  await openCheck(page)
  const voice = page.getByText("Start interview", { exact: true })
  const text = page.getByText("Continue using text")
  await expect(text).toBeDisabled()
  await page.getByText("Test microphone").click()
  await expect(page.getByText("Play it back to check the sound.")).toBeVisible()
  await expect(voice).toBeDisabled()
  await enable(page)
  const video = page.locator("video")
  await expect(video).toHaveCSS("object-fit", "cover")
  expect(await video.evaluate((el) => el.clientHeight)).toBeLessThanOrEqual(192)
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390)
  // Record again with an active camera to catch accidental mixing of tracks.
  await page.getByText("Record again").click()
  await expect(page.getByText("Play it back to check the sound.")).toBeVisible({
    timeout: 10000,
  })
  await expect(voice).toBeEnabled()
  await voice.click()
  await expect(
    page.getByRole("heading", { name: "Interview question" }),
  ).toBeVisible()
  await expectStopped(page)
  expect(await page.evaluate("window.cameraSpy.recordedVideoCounts")).toEqual([
    0, 0,
  ])
  expect(uploads).toEqual([])
})

for (const [name, message] of [
  ["NotAllowedError", "Camera access is blocked"],
  ["NotFoundError", "No camera was found"],
  ["NotReadableError", "The camera is busy"],
] as const) {
  test(`${name} blocks entry until camera retry succeeds without a mic sample`, async ({
    page,
  }) => {
    await openCheck(page)
    await page.evaluate((errorName) => {
      const acquire = navigator.mediaDevices.getUserMedia
      navigator.mediaDevices.getUserMedia = async () => {
        navigator.mediaDevices.getUserMedia = acquire
        throw new DOMException("Camera failure", errorName)
      }
    }, name)
    await page.getByText("Enable camera").click()
    await expect(page.getByRole("alert")).toContainText(message)
    const text = page.getByText("Continue using text")
    await expect(text).toBeDisabled()
    await page.getByText("Retry camera").click()
    await expect(page.getByText("Camera ready")).toBeVisible()
    await text.click()
    await expect(
      page.getByRole("heading", { name: "Interview question" }),
    ).toBeVisible()
    await expectStopped(page)
  })
}

for (const mode of ["Start interview", "Continue using text"]) {
  test(`${mode} uses the refreshed camera requirement`, async ({ page }) => {
    const session = await openCheck(page, false)
    if (mode === "Start interview") {
      await page.getByText("Test microphone").click()
      await expect(
        page.getByText("Play it back to check the sound."),
      ).toBeVisible()
    }
    session.require_camera = true
    await page.getByText(mode, { exact: true }).click()
    await expect(page.getByText("Enable camera")).toBeVisible()
    await expect(page.getByText(mode, { exact: true })).toBeDisabled()
    expect(session.starts).toBe(0)
    await enable(page)
    session.require_camera = false
    // The retry button shows only after a failed check.
    await page.evaluate(() => window.dispatchEvent(new Event("offline")))
    await page.getByText("Retry connection").click()
    await expect(page.getByRole("region", { name: "Camera" })).toHaveCount(0)
    await expectStopped(page)
    await expect(page.getByText(mode, { exact: true })).toBeEnabled()
  })
}

test("A track ending during the final check blocks Start", async ({ page }) => {
  const session = await openCheck(page)
  await enable(page)
  await page.route("**/api/v1/candidate/session", async (route) => {
    await page.evaluate(
      "window.cameraSpy.tracks[0].dispatchEvent(new Event('ended'))",
    )
    await route.fallback()
  })
  await page.getByText("Continue using text").click()
  await expect(page.getByText("Connection: Ready")).toBeVisible()
  await expect(page.getByRole("alert")).toContainText("Camera disconnected")
  await expect(page.getByText("Continue using text")).toBeDisabled()
  await expectStopped(page)
  expect(session.starts).toBe(0)
})

test("A late camera grant is released after HR disables the check", async ({
  page,
}) => {
  const session = await openCheck(page)
  await page.evaluate(() => {
    const acquire = navigator.mediaDevices.getUserMedia
    navigator.mediaDevices.getUserMedia = async (constraints) => {
      await new Promise<void>((resolve) =>
        Object.assign(window, { grantCamera: resolve }),
      )
      return acquire(constraints)
    }
  })
  await page.getByText("Enable camera").click()
  await expect(page.getByText(/Waiting for camera permission/)).toBeVisible()
  session.require_camera = false
  // The retry button shows only after a failed check.
  await page.evaluate(() => window.dispatchEvent(new Event("offline")))
  await page.getByText("Retry connection").click()
  await expect(page.getByRole("region", { name: "Camera" })).toHaveCount(0)
  await page.evaluate("window.grantCamera()")
  await expectStopped(page)
  await expect(page.locator("video")).toHaveCount(0)
})

test("The latest session can drop the camera requirement during Start", async ({
  page,
}) => {
  const session = await openCheck(page)
  await enable(page)
  session.require_camera = false
  await page.route("**/api/v1/candidate/session", async (route) => {
    await page.evaluate(
      "window.cameraSpy.tracks[0].dispatchEvent(new Event('ended'))",
    )
    await route.fallback()
  })
  await page.getByText("Continue using text").click()
  await expect(
    page.getByRole("heading", { name: "Interview question" }),
  ).toBeVisible()
  await expectStopped(page)
  expect(session.starts).toBe(1)
})

test("Permission labels do not decide readiness and a mic failure allows text", async ({
  page,
}) => {
  await page.addInitScript(() => {
    const query = navigator.permissions.query.bind(navigator.permissions)
    navigator.permissions.query = async (descriptor) => {
      if (descriptor.name === "camera") {
        return Object.assign(new EventTarget(), {
          state: "denied",
          onchange: null,
          name: "camera",
        }) as PermissionStatus
      }
      return query(descriptor)
    }
  })
  await openCheck(page)
  await expect(page.getByText("Camera permission: Blocked")).toBeVisible()
  await enable(page)
  await page.evaluate(() => {
    navigator.mediaDevices.getUserMedia = async () => {
      throw new DOMException("Missing microphone", "NotFoundError")
    }
  })
  await page.getByText("Test microphone").click()
  await expect(page.getByText(/No microphone was found/)).toBeVisible()
  await expect(
    page.getByText("Start interview", { exact: true }),
  ).toBeDisabled()
  await page.getByText("Continue using text").click()
  await expect(
    page.getByRole("heading", { name: "Interview question" }),
  ).toBeVisible()
  await expectStopped(page)
})
