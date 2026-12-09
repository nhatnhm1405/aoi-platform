import { expect, type Page, test } from "@playwright/test"

const testOrigin = new URL(
  process.env.PLAYWRIGHT_BASE_URL ?? "http://localhost:5173",
).origin

test.use({
  storageState: { cookies: [], origins: [] },
  permissions: ["microphone"],
  // Full Chromium applies the test-origin override; headless shell does not.
  channel: "chromium",
  launchOptions: {
    args: [
      "--use-fake-device-for-media-stream",
      // CI serves the app over internal HTTP (backend:8000). Enable media APIs
      // for this test origin only; the application still requires HTTPS.
      `--unsafely-treat-insecure-origin-as-secure=${testOrigin}`,
    ],
  },
})

const sessionPath = "**/api/v1/candidate/session"
const readySession = {
  access_state: "ready",
  server_time: "2026-12-09T03:00:00Z",
  candidate: { full_name: "Microphone Candidate", email: "mic@example.com" },
  job_position: { title: "Developer" },
  require_camera: true, // Camera checks are deliberately outside #23.
}

async function mockSession(page: Page) {
  await page.route(sessionPath, (route) =>
    route.fulfill({ json: readySession }),
  )
}

async function openCheck(page: Page) {
  await mockSession(page)
  await page.goto("/join/microphone-test-token")
  await page.getByRole("button", { name: "Confirm", exact: true }).click()
  await expect(
    page.getByRole("heading", { name: "Microphone check" }),
  ).toBeVisible()
  await expect(page.getByText("Connection: API reachable")).toBeVisible()
}

async function recordSample(page: Page) {
  await page.getByRole("button", { name: "Record a 3-second sample" }).click()
  await expect(page.getByText(/Test recording complete/)).toBeVisible()
}

async function trackResources(page: Page) {
  await page.addInitScript(() => {
    const resources = {
      acquired: 0,
      stopped: 0,
      created: [] as string[],
      revoked: [] as string[],
    }
    Object.assign(window, { micResources: resources })
    const acquire = navigator.mediaDevices.getUserMedia.bind(
      navigator.mediaDevices,
    )
    navigator.mediaDevices.getUserMedia = async (constraints) => {
      if (constraints?.video) throw new Error("Camera must not be requested")
      const stream = await acquire(constraints)
      resources.acquired++
      for (const track of stream.getTracks()) {
        const stop = track.stop.bind(track)
        track.stop = () => {
          resources.stopped++
          stop()
        }
      }
      return stream
    }
    const create = URL.createObjectURL.bind(URL)
    URL.createObjectURL = (blob) => {
      const url = create(blob)
      resources.created.push(url)
      return url
    }
    const revoke = URL.revokeObjectURL.bind(URL)
    URL.revokeObjectURL = (url) => {
      resources.revoked.push(url)
      revoke(url)
    }
  })
}

test("Requires a sample, plays it locally, and rechecks the API before starting", async ({
  page,
}) => {
  await trackResources(page)
  const requests: {
    method: string
    url: string
    token: string | undefined
    authorization: string | undefined
  }[] = []
  page.on("request", (request) => {
    if (!request.url().includes("/api/")) return
    requests.push({
      method: request.method(),
      url: request.url(),
      token: request.headers()["x-session-token"],
      authorization: request.headers().authorization,
    })
  })
  await openCheck(page)
  const start = page.getByRole("button", { name: "Start interview" })
  await expect(start).toBeDisabled()
  await recordSample(page)
  await expect(start).toBeEnabled()
  await page.screenshot({
    path: "test-results/aoi23-microphone-desktop.png",
    fullPage: true,
  })
  const audio = page.getByLabel("Test recording playback")
  await expect(audio).toHaveAttribute("src", /^blob:/)
  await audio.evaluate(async (element: HTMLAudioElement) => {
    await element.play()
    element.pause()
  })
  await expect.poll(() => page.evaluate("window.micResources.stopped")).toBe(1)
  const before = requests.length
  await page.route("**/api/v1/candidate/session/start", (route) =>
    route.fulfill({
      status: 409,
      json: { detail: { code: "SESSION_NOT_READY" } },
    }),
  )
  await start.click()
  await expect(
    page.getByText("Microphone and connection checks passed."),
  ).toBeVisible()
  await expect(page.getByRole("alert")).toContainText(
    "configuration is not ready",
  )
  expect(requests.length).toBeGreaterThan(before)
  expect(
    requests.every(
      (request) =>
        ((request.method === "GET" &&
          new URL(request.url).pathname === "/api/v1/candidate/session") ||
          (request.method === "POST" &&
            new URL(request.url).pathname ===
              "/api/v1/candidate/session/start")) &&
        request.token === "microphone-test-token" &&
        !request.authorization &&
        !new URL(request.url).search,
    ),
  ).toBe(true)
})

test("Denied permission offers a retry that can succeed", async ({ page }) => {
  await page.addInitScript(() => {
    const acquire = navigator.mediaDevices.getUserMedia.bind(
      navigator.mediaDevices,
    )
    let calls = 0
    navigator.mediaDevices.getUserMedia = (constraints) => {
      if (++calls === 1)
        return Promise.reject(
          new DOMException("Permission denied", "NotAllowedError"),
        )
      return acquire(constraints)
    }
  })
  await openCheck(page)
  await page.getByRole("button", { name: "Record a 3-second sample" }).click()
  await expect(page.getByRole("alert")).toContainText(
    "Microphone access is blocked",
  )
  await expect(
    page.getByRole("button", { name: "Start interview" }),
  ).toBeDisabled()
  await page.getByRole("button", { name: "Retry microphone" }).click()
  await expect(page.getByLabel("Test recording playback")).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Start interview" }),
  ).toBeEnabled()
})

for (const [name, message] of [
  ["NotFoundError", "No microphone was found"],
  ["NotReadableError", "The microphone is busy or unavailable"],
] as const) {
  test(`${name} leaves Start disabled`, async ({ page }) => {
    await page.addInitScript((name) => {
      navigator.mediaDevices.getUserMedia = () =>
        Promise.reject(new DOMException("Device failure", name))
    }, name)
    await openCheck(page)
    await page.getByRole("button", { name: "Record a 3-second sample" }).click()
    await expect(page.getByRole("alert")).toContainText(message)
    await expect(
      page.getByRole("button", { name: "Start interview" }),
    ).toBeDisabled()
  })
}

for (const missing of ["MediaRecorder", "mediaDevices"] as const) {
  test(`Missing ${missing} gives an actionable error`, async ({ page }) => {
    await page.addInitScript((missing) => {
      Object.defineProperty(
        missing === "MediaRecorder" ? window : navigator,
        missing,
        { value: undefined, configurable: true },
      )
    }, missing)
    await openCheck(page)
    await expect(page.getByRole("alert")).toContainText(
      "using HTTPS or localhost",
    )
    await expect(
      page.getByRole("button", { name: "Start interview" }),
    ).toBeDisabled()
  })
}

test("An API failure blocks Start until a successful retry", async ({
  page,
}) => {
  await openCheck(page)
  await recordSample(page)
  await page.route(sessionPath, (route) => route.abort())
  await page.getByRole("button", { name: "Start interview" }).click()
  await expect(page.getByRole("alert")).toContainText(
    "Cannot reach the interview",
  )
  await expect(
    page.getByRole("button", { name: "Start interview" }),
  ).toBeDisabled()
  await expect(
    page.getByText("Microphone and connection checks passed."),
  ).toHaveCount(0)
  await page.unroute(sessionPath)
  await mockSession(page)
  await page.getByRole("button", { name: "Retry connection" }).click()
  await expect(
    page.getByRole("button", { name: "Start interview" }),
  ).toBeEnabled()
})

test("Going offline invalidates a previously successful connection check", async ({
  page,
}) => {
  await openCheck(page)
  await recordSample(page)
  await page.evaluate(() => window.dispatchEvent(new Event("offline")))
  await expect(page.getByRole("alert")).toContainText("You are offline")
  await expect(
    page.getByRole("button", { name: "Start interview" }),
  ).toBeDisabled()
})

test("A changed session status replaces the check and releases an active microphone", async ({
  page,
}) => {
  await trackResources(page)
  await openCheck(page)
  await page.getByRole("button", { name: "Record a 3-second sample" }).click()
  await expect(page.getByText(/Recording for 3 seconds/)).toBeVisible()
  await page.route(sessionPath, (route) =>
    route.fulfill({
      json: { access_state: "expired", server_time: readySession.server_time },
    }),
  )
  await page.getByRole("button", { name: "Retry connection" }).click()
  await expect(
    page.getByRole("heading", { name: "Link expired" }),
  ).toBeVisible()
  await expect.poll(() => page.evaluate("window.micResources.stopped")).toBe(1)
  await expect(
    page.getByRole("button", { name: "Start interview" }),
  ).toHaveCount(0)
})

test("Recording again discards the old audio and Cancel releases the microphone", async ({
  page,
}) => {
  await trackResources(page)
  await openCheck(page)
  await recordSample(page)
  const firstUrl = await page
    .getByLabel("Test recording playback")
    .getAttribute("src")
  await page.getByRole("button", { name: "Record again" }).click()
  await expect(page.getByText(/Recording for 3 seconds/)).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Start interview" }),
  ).toBeDisabled()
  await expect(page.getByLabel("Test recording playback")).toHaveCount(0)
  expect(await page.evaluate("window.micResources.revoked")).toContain(firstUrl)
  await page.getByRole("button", { name: "Cancel recording" }).click()
  await expect.poll(() => page.evaluate("window.micResources.stopped")).toBe(2)
  await expect(
    page.getByRole("button", { name: "Start interview" }),
  ).toBeDisabled()
})

test("Permission arriving after cancellation is released without creating a recording", async ({
  page,
}) => {
  await trackResources(page)
  await page.addInitScript(() => {
    const acquire = navigator.mediaDevices.getUserMedia.bind(
      navigator.mediaDevices,
    )
    navigator.mediaDevices.getUserMedia = (constraints) =>
      new Promise((resolve, reject) => {
        Object.assign(window, {
          resolveMicrophone: () => acquire(constraints).then(resolve, reject),
        })
      })
  })
  await openCheck(page)
  await page.getByRole("button", { name: "Record a 3-second sample" }).click()
  await expect(
    page.getByText(/Waiting for microphone permission/),
  ).toBeVisible()
  await page.getByRole("button", { name: "Cancel recording" }).click()
  await page.evaluate("window.resolveMicrophone()")
  await expect.poll(() => page.evaluate("window.micResources.stopped")).toBe(1)
  await expect(page.getByLabel("Test recording playback")).toHaveCount(0)
  await expect(
    page.getByRole("button", { name: "Start interview" }),
  ).toBeDisabled()
})

test("Mobile check has no horizontal overflow", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await openCheck(page)
  await recordSample(page)
  expect(
    await page.evaluate(
      () =>
        document.documentElement.scrollWidth -
        document.documentElement.clientWidth,
    ),
  ).toBe(0)
  await page.screenshot({
    path: "test-results/aoi23-microphone-mobile.png",
    fullPage: true,
  })
})

test("An empty recording cannot pass the microphone check", async ({
  page,
}) => {
  await page.addInitScript(() => {
    Object.defineProperty(window, "MediaRecorder", {
      value: class {
        state = "inactive"
        mimeType = "audio/webm"
        onstop: (() => void) | null = null
        start() {
          this.state = "recording"
        }
        stop() {
          this.state = "inactive"
          this.onstop?.()
        }
      },
    })
  })
  await openCheck(page)
  await page.getByRole("button", { name: "Record a 3-second sample" }).click()
  await expect(page.getByRole("alert")).toContainText("Could not record")
  await expect(
    page.getByRole("button", { name: "Start interview" }),
  ).toBeDisabled()
  await expect(page.getByLabel("Test recording playback")).toHaveCount(0)
})

test("Revoking permission during the final API check cannot report readiness", async ({
  page,
  context,
}) => {
  await trackResources(page)
  await openCheck(page)
  await recordSample(page)
  let release: (() => void) | undefined
  await page.route(sessionPath, async (route) => {
    await new Promise<void>((resolve) => {
      release = resolve
    })
    await route.fulfill({ json: readySession })
  })
  await page.getByRole("button", { name: "Start interview" }).click()
  await expect.poll(() => Boolean(release)).toBe(true)
  await context.clearPermissions()
  await expect(page.getByRole("alert")).toContainText(
    "Microphone permission is no longer available",
  )
  release?.()
  await expect(page.getByText("Connection: API reachable")).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Start interview" }),
  ).toBeDisabled()
  await expect(
    page.getByText("Microphone and connection checks passed."),
  ).toHaveCount(0)
  expect(await page.evaluate("window.micResources.revoked.length")).toBe(1)
})

test("An unresponsive API times out and allows retry", async ({ page }) => {
  await openCheck(page)
  await page.route(sessionPath, () => {})
  await page.getByRole("button", { name: "Retry connection" }).click()
  await expect(page.getByText("Connection: Checking…")).toBeVisible()
  await expect(page.getByRole("alert")).toContainText(
    "Cannot reach the interview",
    { timeout: 12_000 },
  )
  await expect(
    page.getByRole("button", { name: "Retry connection" }),
  ).toBeEnabled()
  await page.unroute(sessionPath)
  await mockSession(page)
  await page.getByRole("button", { name: "Retry connection" }).click()
  await expect(page.getByText("Connection: API reachable")).toBeVisible()
})
