import { expect, type Page, test } from "@playwright/test"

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

function turn(
  id = "turn-1",
  question = "Explain how you solve a difficult problem.",
) {
  return {
    turn_id: id,
    turn_no: 1,
    is_follow_up: false,
    question_text: question,
    audio_url: `/api/v1/candidate/turns/${id}/audio`,
    progress: { answered_base: 0, question_count: 2 },
    server_time: new Date().toISOString(),
    ends_at: new Date(Date.now() + 600_000).toISOString(),
    remaining_seconds: 600,
  }
}

async function openMock(
  page: Page,
  options: { failStart?: boolean; question?: string; audio?: boolean } = {},
) {
  const first = turn("turn-1", options.question)
  await page.route("**/api/v1/candidate/session", (route) =>
    route.fulfill({
      json: {
        access_state: "ready",
        server_time: new Date().toISOString(),
        candidate: { full_name: "Voice Candidate", email: "voice@example.com" },
        job_position: { title: "Developer" },
      },
    }),
  )
  await page.route("**/api/v1/candidate/session/start", (route) =>
    route.fulfill(
      options.failStart
        ? { status: 409, json: { detail: { code: "SESSION_ALREADY_STARTED" } } }
        : { json: first },
    ),
  )
  await page.route("**/api/v1/candidate/session/current-turn", (route) =>
    route.fulfill({ json: first }),
  )
  await page.route("**/api/v1/candidate/turns/*/audio", (route) =>
    options.audio
      ? route.fulfill({ contentType: "audio/wav", body: silentWav() })
      : route.fulfill({
          status: 502,
          json: { detail: { code: "TTS_UNAVAILABLE" } },
        }),
  )
  await page.goto("/join/voice-test")
  await page.getByRole("button", { name: "Confirm", exact: true }).click()
  await expect(page.getByText("Connection: API reachable")).toBeVisible()
}

function silentWav() {
  const data = Buffer.alloc(6444)
  data.write("RIFF")
  data.writeUInt32LE(data.length - 8, 4)
  data.write("WAVEfmt ", 8)
  data.writeUInt32LE(16, 16)
  data.writeUInt16LE(1, 20)
  data.writeUInt16LE(1, 22)
  data.writeUInt32LE(16000, 24)
  data.writeUInt32LE(32000, 28)
  data.writeUInt16LE(2, 32)
  data.writeUInt16LE(16, 34)
  data.write("data", 36)
  data.writeUInt32LE(data.length - 44, 40)
  return data
}

test("Text-only entry works without a microphone; duplicate clicks send once and finish", async ({
  page,
}) => {
  await page.addInitScript(() =>
    Object.defineProperty(navigator, "mediaDevices", {
      value: undefined,
      configurable: true,
    }),
  )
  await openMock(page, { failStart: true })
  await page.getByRole("button", { name: "Continue using text" }).click()
  await page.getByRole("button", { name: "Continue interview" }).click()
  await expect(
    page.getByRole("heading", { name: "Interview question" }),
  ).toBeVisible()
  await expect(page.getByText(/Question audio is unavailable/)).toBeVisible()
  const textbox = page.getByLabel("Type your answer")
  await textbox.fill("   ")
  await expect(
    page.getByRole("button", { name: "Send answer", exact: true }),
  ).toBeDisabled()
  await textbox.fill("My typed answer")
  let calls = 0
  let complete: (() => void) | undefined
  await page.route(
    "**/api/v1/candidate/turns/turn-1/answer/text",
    async (route) => {
      calls++
      expect(route.request().headers()["x-session-token"]).toBe("voice-test")
      expect(route.request().headers().authorization).toBeUndefined()
      expect(route.request().postDataJSON()).toEqual({
        text: "My typed answer",
      })
      await new Promise<void>((resolve) => {
        complete = resolve
      })
      await route.fulfill({
        json: {
          answered_turn: {
            turn_id: "turn-1",
            answer_text: "My typed answer",
            answer_mode: "text",
          },
          session_state: "completed",
          next_turn: null,
        },
      })
    },
  )
  await page
    .getByRole("button", { name: "Send answer", exact: true })
    .dblclick()
  await expect(
    page.getByRole("button", { name: "Sending answer…" }),
  ).toBeDisabled()
  await expect.poll(() => calls).toBe(1)
  complete?.()
  await expect(
    page.getByRole("heading", { name: "Interview completed" }),
  ).toBeVisible()
})

for (const code of ["STT_EMPTY", "STT_UNAVAILABLE"]) {
  test(`${code} falls back to text and releases the microphone`, async ({
    page,
  }) => {
    await openMock(page)
    await page.getByRole("button", { name: "Continue using text" }).click()
    await page
      .getByRole("button", { name: "Voice answer", exact: true })
      .click()
    await page.route(
      "**/api/v1/candidate/turns/*/answer/voice",
      async (route) => {
        expect(route.request().headers()["content-type"]).toContain(
          "multipart/form-data;",
        )
        expect(
          route.request().postDataBuffer()?.includes(Buffer.from("RIFF")),
        ).toBeTruthy()
        await route.fulfill({
          status: code === "STT_EMPTY" ? 422 : 502,
          json: { detail: { code } },
        })
      },
    )
    await page
      .getByRole("button", { name: "Record answer", exact: true })
      .click()
    await expect(
      page.getByRole("button", { name: "Stop recording" }),
    ).toBeVisible()
    await page.waitForTimeout(1100)
    await page.getByRole("button", { name: "Stop recording" }).click()
    await expect(page.getByText("Recording ready to send.")).toBeVisible()
    await page.getByRole("button", { name: "Send answer", exact: true }).click()
    await expect(page.getByLabel("Type your answer")).toBeVisible()
    await expect(page.getByRole("alert")).toContainText(
      code === "STT_EMPTY"
        ? "No speech was recognized"
        : "Transcription is unavailable",
    )
    await page.getByLabel("Type your answer").fill("Text fallback")
    await page.route("**/api/v1/candidate/turns/*/answer/text", (route) =>
      route.fulfill({
        json: {
          answered_turn: {
            turn_id: "turn-1",
            answer_text: "Text fallback",
            answer_mode: "text",
          },
          session_state: "in_progress",
          next_turn: turn("turn-2", "Next question"),
        },
      }),
    )
    await page.getByRole("button", { name: "Send answer", exact: true }).click()
    await expect(page.getByText("Next question", { exact: true })).toBeVisible()
  })
}

test("Switching to text while waiting for permission releases a late microphone", async ({
  page,
}) => {
  await page.addInitScript(() => {
    const acquire = navigator.mediaDevices.getUserMedia.bind(
      navigator.mediaDevices,
    )
    let released = false
    Object.assign(window, { lateMicReleased: () => released })
    navigator.mediaDevices.getUserMedia = (constraints) =>
      new Promise((resolve) => {
        Object.assign(window, {
          grantLateMic: async () => {
            const stream = await acquire(constraints)
            const track = stream.getAudioTracks()[0]
            const stop = track.stop.bind(track)
            track.stop = () => {
              released = true
              stop()
            }
            resolve(stream)
          },
        })
      })
  })
  await openMock(page)
  await page.getByRole("button", { name: "Continue using text" }).click()
  await page.getByRole("button", { name: "Voice answer", exact: true }).click()
  await page.getByRole("button", { name: "Record answer", exact: true }).click()
  await expect(
    page.getByText("Waiting for microphone permission…"),
  ).toBeVisible()
  await page.getByRole("button", { name: "Text answer", exact: true }).click()
  await page.evaluate("window.grantLateMic()")
  await expect.poll(() => page.evaluate("window.lateMicReleased()")).toBe(true)
  await expect(page.getByLabel("Type your answer")).toBeVisible()
})

test("TTS Blob is revoked on next turn, and long content fits mobile", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.addInitScript(() => {
    const urls: string[] = []
    Object.assign(window, { revokedAudio: urls })
    const revoke = URL.revokeObjectURL.bind(URL)
    URL.revokeObjectURL = (url) => {
      urls.push(url)
      revoke(url)
    }
  })
  await openMock(page, { audio: true, question: "Question".repeat(100) })
  await page.getByRole("button", { name: "Continue using text" }).click()
  const audio = page.getByLabel("Question audio")
  await expect(audio).toHaveAttribute("src", /^blob:/)
  const url = await audio.getAttribute("src")
  await page.getByLabel("Type your answer").fill("An answer")
  await page.screenshot({
    path: "test-results/aoi25-mobile.png",
    fullPage: true,
  })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  )
  await page.route("**/api/v1/candidate/turns/*/answer/text", (route) =>
    route.fulfill({
      json: {
        answered_turn: {
          turn_id: "turn-1",
          answer_text: "An answer",
          answer_mode: "text",
        },
        session_state: "in_progress",
        next_turn: turn("turn-2", "Next question"),
      },
    }),
  )
  await page.getByRole("button", { name: "Send answer", exact: true }).click()
  await expect(page.getByText("Next question", { exact: true })).toBeVisible()
  expect(await page.evaluate("window.revokedAudio")).toContain(url)
})

test("Network failure keeps the typed answer for an explicit retry", async ({
  page,
}) => {
  await openMock(page)
  await page.getByRole("button", { name: "Continue using text" }).click()
  await page.getByLabel("Type your answer").fill("Keep this answer")
  await page.route("**/api/v1/candidate/turns/*/answer/text", (route) =>
    route.abort(),
  )
  await page.getByRole("button", { name: "Send answer", exact: true }).click()
  await expect(page.getByRole("alert")).toContainText(
    "Could not send your answer",
  )
  await expect(page.getByLabel("Type your answer")).toHaveValue(
    "Keep this answer",
  )
  await expect(
    page.getByRole("button", { name: "Send answer", exact: true }),
  ).toBeEnabled()
})

test("Retry after a lost final response recognizes the completed interview", async ({
  page,
}) => {
  await openMock(page)
  await page.getByRole("button", { name: "Continue using text" }).click()
  await page.getByLabel("Type your answer").fill("Final answer")
  await page.route("**/api/v1/candidate/turns/*/answer/text", (route) =>
    route.fulfill({
      status: 409,
      json: { detail: { code: "TURN_ALREADY_ANSWERED" } },
    }),
  )
  await page.route("**/api/v1/candidate/session/current-turn", (route) =>
    route.fulfill({
      status: 409,
      json: { detail: { code: "SESSION_ENDED" } },
    }),
  )
  await page.route("**/api/v1/candidate/session", (route) =>
    route.fulfill({ json: { access_state: "completed" } }),
  )
  await page.getByRole("button", { name: "Send answer", exact: true }).click()
  await expect(
    page.getByRole("heading", { name: "Interview completed" }),
  ).toBeVisible()
})

test("Successful microphone check starts in voice mode and supports text while recording", async ({
  page,
}) => {
  await openMock(page)
  await page.getByRole("button", { name: "Record a 3-second sample" }).click()
  await expect(page.getByLabel("Test recording playback")).toBeVisible()
  await page
    .getByRole("button", { name: "Start interview", exact: true })
    .click()
  await expect(
    page.getByRole("heading", { name: "Interview question" }),
  ).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Voice answer", exact: true }),
  ).toHaveAttribute("aria-pressed", "true")
  await page.getByRole("button", { name: "Record answer", exact: true }).click()
  await expect(
    page.getByRole("button", { name: "Stop recording" }),
  ).toBeVisible()
  await page.getByRole("button", { name: "Text answer", exact: true }).click()
  await expect(page.getByLabel("Type your answer")).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Stop recording" }),
  ).toHaveCount(0)
  await page.setViewportSize({ width: 1440, height: 1000 })
  await page.screenshot({
    path: "test-results/aoi25-desktop.png",
    fullPage: true,
  })
})

test("Real backend with fake AI accepts voice and text through completion", async ({
  page,
  request,
}) => {
  await page.goto((await createInterviewSession(request)).path)
  await page.getByRole("button", { name: "Confirm", exact: true }).click()
  await page.getByRole("button", { name: "Continue using text" }).click()
  await expect(
    page.getByRole("heading", { name: "Interview question" }),
  ).toBeVisible()
  await page.getByRole("button", { name: "Voice answer", exact: true }).click()
  await page.getByRole("button", { name: "Record answer", exact: true }).click()
  await expect(
    page.getByRole("button", { name: "Stop recording" }),
  ).toBeVisible()
  await page.waitForTimeout(1100)
  await page.getByRole("button", { name: "Stop recording" }).click()
  await expect(page.getByText("Recording ready to send.")).toBeVisible()
  const voice = page.waitForResponse("**/answer/voice")
  await page.getByRole("button", { name: "Send answer", exact: true }).click()
  expect((await voice).status()).toBe(200)
  // Fake AI may ask up to two follow-ups. Finish remaining turns using text.
  for (
    let i = 0;
    i < 3 &&
    (await page
      .getByRole("heading", { name: "Interview completed" })
      .count()) === 0;
    i++
  ) {
    await page.getByRole("button", { name: "Text answer", exact: true }).click()
    await page
      .getByLabel("Type your answer")
      .fill("A detailed typed answer about the project.")
    const answer = page.waitForResponse("**/answer/text")
    await page.getByRole("button", { name: "Send answer", exact: true }).click()
    expect((await answer).status()).toBe(200)
  }
  await expect(
    page.getByRole("heading", { name: "Interview completed" }),
  ).toBeVisible()
})

test("Orb follows audio, recording and submit states; follow-ups keep base progress", async ({
  page,
}) => {
  await openMock(page, { audio: true })
  await page.getByRole("button", { name: "Continue using text" }).click()
  const player = page.getByLabel("Question audio")
  await expect(player).toBeVisible()
  await player.evaluate((element: HTMLAudioElement) => {
    element.loop = true
    return element.play()
  })
  const phase = page.getByTestId("interview-phase")
  await expect(phase).toHaveAttribute("data-state", "speaking")
  await player.evaluate((element: HTMLAudioElement) => element.pause())
  await expect(phase).toHaveAttribute("data-state", "listening")
  let complete: (() => void) | undefined
  await page.route(
    "**/api/v1/candidate/turns/turn-1/answer/text",
    async (route) => {
      await new Promise<void>((resolve) => {
        complete = resolve
      })
      await route.fulfill({
        json: {
          answered_turn: {
            turn_id: "turn-1",
            answer_text: "My answer",
            answer_mode: "text",
          },
          session_state: "in_progress",
          next_turn: {
            ...turn("follow-up", "What was your contribution?"),
            turn_no: 2,
            is_follow_up: true,
          },
        },
      })
    },
  )
  await page.getByLabel("Type your answer").fill("My answer")
  await page.getByRole("button", { name: "Send answer", exact: true }).click()
  await expect(phase).toHaveAttribute("data-state", "thinking")
  complete?.()
  await expect(
    page.getByRole("heading", { name: "Follow-up question" }),
  ).toBeVisible()
  await expect(
    page.getByText("What was your contribution?", { exact: true }),
  ).toBeVisible()
  await expect(
    page.getByRole("progressbar", { name: "Interview progress" }),
  ).toHaveAttribute("aria-valuenow", "0")
})

test("Resume retries current-turn and keeps the follow-up and deadline while waiting", async ({
  page,
}) => {
  await page.clock.install()
  const followUp = {
    ...turn("follow-up", "What did you learn?"),
    turn_no: 3,
    is_follow_up: true,
    progress: { answered_base: 1, question_count: 2 },
    server_time: "2026-01-01T10:08:00Z",
    ends_at: "2026-01-01T10:10:00Z",
    remaining_seconds: 120,
  }
  await page.route("**/api/v1/candidate/session", (route) =>
    route.fulfill({ json: { access_state: "in_progress" } }),
  )
  let reads = 0
  await page.route("**/api/v1/candidate/session/current-turn", (route) => {
    expect(route.request().headers()["x-session-token"]).toBe("resume")
    return ++reads === 1 ? route.abort() : route.fulfill({ json: followUp })
  })
  let audio = 0
  await page.route("**/api/v1/candidate/turns/follow-up/audio", (route) => {
    audio++
    return route.fulfill({ contentType: "audio/wav", body: silentWav() })
  })
  await page.goto("/join/resume")
  await page.getByRole("button", { name: "Try again" }).click()
  await expect(page.getByText("1 / 2", { exact: true })).toBeVisible()
  await expect(page.getByRole("timer")).toHaveText("2:00")
  await page.clock.fastForward(30000)
  await expect(page.getByRole("timer")).toHaveText("1:30")
  await expect(page.getByText(followUp.question_text)).toHaveCount(0)
  expect(audio).toBe(0)
  await page.getByRole("button", { name: "Continue interview" }).click()
  await expect(page.getByText(followUp.question_text)).toBeVisible()
  await expect(page.getByLabel("Question audio")).toBeVisible()
  await page.clock.fastForward(10000)
  await expect(page.getByRole("timer")).toHaveText("1:20")
  expect(reads).toBe(2)
  expect(audio).toBe(1)
})

test("Resume cannot enter the room after the deadline on the prompt", async ({
  page,
}) => {
  await page.clock.install()
  await page.route("**/api/v1/candidate/session", (route) =>
    route.fulfill({ json: { access_state: "in_progress" } }),
  )
  await page.route("**/api/v1/candidate/session/current-turn", (route) =>
    route.fulfill({ json: turn() }),
  )
  await page.goto("/join/timeout")
  await expect(
    page.getByRole("button", { name: "Continue interview" }),
  ).toBeVisible()
  await page.clock.fastForward(601000)
  await expect(
    page.getByText("Time is up, your interview is being finalized"),
  ).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Continue interview" }),
  ).toHaveCount(0)
})
