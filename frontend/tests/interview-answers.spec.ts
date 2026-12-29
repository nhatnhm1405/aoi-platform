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
  await expect(page.getByText("Connection: Ready")).toBeVisible()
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
    page.getByRole("region", { name: "Interview room" }),
  ).toBeVisible()
  await expect(page.getByText("Audio unavailable")).toBeVisible()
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
  await expect(page.getByTestId("interview-phase")).toHaveAttribute(
    "data-state",
    "loading",
  )
  await expect(page.getByRole("button", { name: "Send answer" })).toHaveCount(0)
  await expect.poll(() => calls).toBe(1)
  complete?.()
  await expect(
    page.getByRole("heading", { name: "Thank you. You can close this tab." }),
  ).toBeVisible()
})

async function openVoice(page: Page) {
  await openMock(page)
  await page.getByRole("button", { name: "Continue using text" }).click()
  await page.getByRole("button", { name: "Answer by voice" }).click()
}

async function recordAnswer(page: Page, duration = 1100, again = false) {
  await page
    .getByRole("button", {
      name: again ? "Record again" : "Record answer",
      exact: true,
    })
    .click()
  const stop = page.getByRole("button", { name: "Stop recording" })
  await expect(stop).toBeVisible()
  await expect(page.getByRole("alert")).toHaveCount(0)
  await expect(page.getByRole("button", { name: "Send answer" })).toHaveCount(0)
  await page.waitForTimeout(duration)
  await stop.click()
  await expect(page.getByRole("button", { name: "Send answer" })).toBeEnabled()
}

function nextAnswer(mode: "voice" | "text") {
  return {
    answered_turn: {
      turn_id: "turn-1",
      answer_text: "Answer",
      answer_mode: mode,
    },
    session_state: "in_progress",
    next_turn: turn("turn-2", "Next question"),
  }
}

test("Re-record sends only the last WAV, even on repeated clicks", async ({
  page,
}) => {
  await openVoice(page)
  // Measure both encoded WAVs independently of the multipart upload.
  const wavSizes = await page.evaluateHandle(() => {
    const sizes: number[] = []
    window.Blob = new Proxy(Blob, {
      construct(target, args) {
        const blob = Reflect.construct(target, args) as Blob
        if (blob.type === "audio/wav") sizes.push(blob.size)
        return blob
      },
    })
    return sizes
  })
  const uploads: Buffer[] = []
  await page.route(
    "**/api/v1/candidate/turns/*/answer/voice",
    async (route) => {
      expect(route.request().headers()["content-type"]).toContain(
        "multipart/form-data;",
      )
      uploads.push(route.request().postDataBuffer()!)
      await route.fulfill({ json: nextAnswer("voice") })
    },
  )
  await recordAnswer(page)
  await recordAnswer(page, 3000, true)
  const sizes = await wavSizes.jsonValue()
  expect(sizes).toHaveLength(2)
  expect(sizes[1]).toBeGreaterThan(sizes[0])
  expect(uploads).toHaveLength(0)
  await page
    .getByRole("button", { name: "Send answer" })
    .evaluate((button: HTMLButtonElement) => {
      button.click()
      button.click()
    })
  await expect(page.getByText("Next question", { exact: true })).toBeVisible()
  expect(uploads).toHaveLength(1)
  const body = uploads[0]
  const start = body.indexOf("RIFF")
  expect(start).toBeGreaterThan(0)
  expect(body.readUInt32LE(start + 4) + 8).toBe(sizes[1])
  expect(body.lastIndexOf("\r\n--") - start).toBe(sizes[1])
})

test("Re-record is disabled at zero while the current answer can still be sent", async ({
  page,
}) => {
  await page.clock.install()
  await openVoice(page)
  await recordAnswer(page)
  const again = page.getByRole("button", { name: "Record again" })
  await expect(again).toBeEnabled()
  await page.clock.fastForward(600000)
  await expect(page.getByRole("timer")).toHaveText("0:00")
  await expect(again).toBeDisabled()
  await expect(
    page.getByRole("button", { name: "Type", exact: true }),
  ).toHaveCount(0)
  await page.route("**/api/v1/candidate/turns/turn-1/answer/voice", (route) =>
    route.fulfill({
      json: {
        ...nextAnswer("voice"),
        session_state: "completed",
        next_turn: null,
      },
    }),
  )
  await page.getByRole("button", { name: "Send answer" }).click()
  await expect(
    page.getByRole("heading", { name: "Thank you. You can close this tab." }),
  ).toBeVisible()
})

for (const [code, retry] of [
  ["STT_EMPTY", "voice"],
  ["STT_EMPTY", "text"],
  ["STT_UNAVAILABLE", "voice"],
  ["STT_UNAVAILABLE", "text"],
] as const) {
  test(`${code} allows retry by ${retry} on the same turn`, async ({
    page,
  }) => {
    await openVoice(page)
    let attempts = 0
    await page.route(
      "**/api/v1/candidate/turns/turn-1/answer/voice",
      (route) => {
        if (++attempts === 1)
          return route.fulfill({
            status: code === "STT_EMPTY" ? 422 : 502,
            json: { detail: { code } },
          })
        return route.fulfill({ json: nextAnswer("voice") })
      },
    )
    await page.route("**/api/v1/candidate/turns/turn-1/answer/text", (route) =>
      route.fulfill({ json: nextAnswer("text") }),
    )
    await recordAnswer(page)
    const send = page.getByRole("button", { name: "Send answer", exact: true })
    await send.click()
    const voice = page.getByRole("button", { name: "Answer by voice" })
    if (code === "STT_EMPTY") {
      await expect(page.getByRole("alert")).toContainText(
        "record your answer again",
      )
      await expect(send).toHaveCount(0)
      if (retry === "text")
        await page.getByRole("button", { name: "Type", exact: true }).click()
    } else {
      await expect(page.getByLabel("Type your answer")).toBeVisible()
      await expect(page.getByRole("alert")).toContainText(
        "Transcription is unavailable",
      )
      if (retry === "voice") await voice.click()
    }
    if (retry === "voice") await recordAnswer(page)
    else await page.getByLabel("Type your answer").fill("Text fallback")
    await send.click()
    await expect(page.getByText("Next question", { exact: true })).toBeVisible()
    expect(attempts).toBe(retry === "voice" ? 2 : 1)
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
  await page.getByRole("button", { name: "Answer by voice" }).click()
  await page.getByRole("button", { name: "Record answer", exact: true }).click()
  await expect(
    page.getByText("Waiting for microphone permission…"),
  ).toBeVisible()
  await page.getByRole("button", { name: "Type", exact: true }).click()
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
    page.getByRole("heading", { name: "Thank you. You can close this tab." }),
  ).toBeVisible()
})

test("Successful microphone check starts in voice mode and supports text while recording", async ({
  page,
}) => {
  await openMock(page)
  await page.getByRole("button", { name: "Test microphone" }).click()
  await expect(page.getByLabel("Test recording playback")).toBeVisible()
  await page
    .getByRole("button", { name: "Start interview", exact: true })
    .click()
  await expect(
    page.getByRole("region", { name: "Interview room" }),
  ).toBeVisible()
  await recordAnswer(page)
  const track = await page.evaluateHandle(() => {
    const acquire = navigator.mediaDevices.getUserMedia.bind(
      navigator.mediaDevices,
    )
    const tracks: MediaStreamTrack[] = []
    navigator.mediaDevices.getUserMedia = async (constraints) => {
      const stream = await acquire(constraints)
      tracks.push(...stream.getAudioTracks())
      return stream
    }
    return tracks
  })
  await page.getByRole("button", { name: "Record again" }).click()
  await expect(
    page.getByRole("button", { name: "Stop recording" }),
  ).toBeVisible()
  await page.getByRole("button", { name: "Type", exact: true }).click()
  await expect(page.getByLabel("Type your answer")).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Stop recording" }),
  ).toHaveCount(0)
  expect(
    await track.evaluate((tracks) => tracks.map((item) => item.readyState)),
  ).toEqual(["ended"])
  await page.setViewportSize({ width: 1440, height: 1000 })
  await page.screenshot({
    path: "test-results/aoi25-desktop.png",
    fullPage: true,
  })
})

test("Real backend with fake AI accepts a live voice answer and text through completion", async ({
  page,
  request,
}) => {
  await page.goto((await createInterviewSession(request)).path)
  await page.getByRole("button", { name: "Confirm", exact: true }).click()
  await page.getByRole("button", { name: "Continue using text" }).click()
  await expect(
    page.getByRole("region", { name: "Interview room" }),
  ).toBeVisible()
  await page.getByRole("button", { name: "Answer by voice" }).click()
  await page.getByRole("button", { name: "Record answer", exact: true }).click()
  await expect(
    page.getByRole("button", { name: "Stop recording" }),
  ).toBeVisible()
  // Fake AI hears one more word per audio chunk over the live WebSocket.
  const live = page.getByRole("region", { name: "Live transcript" })
  await expect(live).toContainText("This is")
  await page.waitForTimeout(1100)
  await page.getByRole("button", { name: "Stop recording" }).click()
  await expect(page.getByRole("button", { name: "Send answer" })).toBeEnabled()
  await expect(live).toContainText("This is a fake transcript.")
  const voice = page.waitForResponse("**/answer/live")
  await page.getByRole("button", { name: "Send answer", exact: true }).click()
  const sent = await voice
  expect(sent.status()).toBe(200)
  expect((await sent.json()).answered_turn).toMatchObject({
    answer_text: "This is a fake transcript.",
    answer_mode: "voice",
  })
  // Fake AI may ask up to two follow-ups. Finish remaining turns using text.
  for (
    let i = 0;
    i < 3 &&
    (await page
      .getByRole("heading", { name: "Thank you. You can close this tab." })
      .count()) === 0;
    i++
  ) {
    await page.getByRole("button", { name: "Type", exact: true }).click()
    await page
      .getByLabel("Type your answer")
      .fill("A detailed typed answer about the project.")
    const answer = page.waitForResponse("**/answer/text")
    await page.getByRole("button", { name: "Send answer", exact: true }).click()
    expect((await answer).status()).toBe(200)
  }
  await expect(
    page.getByRole("heading", { name: "Thank you. You can close this tab." }),
  ).toBeVisible()
})

test("Icon follows audio, recording and submit states; follow-ups keep base progress", async ({
  page,
}) => {
  await openMock(page, { audio: true })
  await page.getByRole("button", { name: "Continue using text" }).click()
  const player = page.getByLabel("Question audio")
  await expect(player).toBeAttached()
  await player.evaluate((element: HTMLAudioElement) => {
    element.loop = true
    return element.play()
  })
  const phase = page.getByTestId("interview-phase")
  await expect(phase).toHaveAttribute("data-state", "speaking")
  await player.evaluate((element: HTMLAudioElement) => element.pause())
  await expect(phase).toHaveAttribute("data-state", "yourTurn")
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
  await expect(phase).toHaveAttribute("data-state", "loading")
  // "loading" shows before the request reaches the route above.
  await expect.poll(() => Boolean(complete)).toBe(true)
  complete?.()
  await expect(
    page.getByText("What was your contribution?", { exact: true }),
  ).toBeVisible()
  // Candidates are not told that a question is a follow-up.
  await expect(page.getByText(/follow-up/i)).toHaveCount(0)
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
  await expect(page.getByLabel("Question audio")).toBeAttached()
  await page.clock.fastForward(10000)
  await expect(page.getByRole("timer")).toHaveText("1:20")
  await recordAnswer(page)
  await recordAnswer(page, 1100, true)
  await expect(page.getByText(followUp.question_text)).toBeVisible()
  await expect(page.getByRole("timer")).toHaveText(/^1:[01]\d$/)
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

// Issue #111: live speech to text over WebSocket, the WAV as fallback.
type LiveScript = {
  // What the server answers to the token, then to "eof".
  open?: "ready" | "STT_UNAVAILABLE"
  final?: { text: string; signature?: string }
}

async function mockLive(page: Page, scripts: LiveScript[]) {
  const seen: { token?: string; chunks: number; eof: boolean }[] = []
  await page.routeWebSocket("**/api/v1/candidate/turns/*/answer/live", (ws) => {
    const script = scripts[Math.min(seen.length, scripts.length - 1)]
    const state: { token?: string; chunks: number; eof: boolean } = {
      chunks: 0,
      eof: false,
    }
    seen.push(state)
    ws.onMessage((message) => {
      if (typeof message !== "string") {
        state.chunks++
        if (state.chunks % 5 === 1)
          ws.send(
            JSON.stringify({ type: "partial", text: `heard ${state.chunks}` }),
          )
        return
      }
      if (state.token === undefined) {
        state.token = JSON.parse(message).token
        if ((script.open ?? "ready") === "ready")
          ws.send(JSON.stringify({ type: "ready" }))
        else {
          ws.send(JSON.stringify({ type: "error", code: script.open }))
          ws.close({ code: 1011 })
        }
        return
      }
      if (message === "eof") {
        state.eof = true
        ws.send(JSON.stringify({ type: "final", ...script.final }))
        ws.close({ code: 1000 })
      }
    })
  })
  return seen
}

test("Live transcript is shown while speaking and sent as the answer", async ({
  page,
}) => {
  const seen = await mockLive(page, [
    { final: { text: "Em dùng Docker và PostgreSQL.", signature: "1.abc" } },
  ])
  await openVoice(page)
  const live = page.getByRole("region", { name: "Live transcript" })
  const sent: unknown[] = []
  await page.route("**/api/v1/candidate/turns/turn-1/answer/live", (route) => {
    expect(route.request().headers()["x-session-token"]).toBe("voice-test")
    sent.push(route.request().postDataJSON())
    return route.fulfill({ json: nextAnswer("voice") })
  })
  let uploads = 0
  await page.route("**/api/v1/candidate/turns/*/answer/voice", (route) => {
    uploads++
    return route.fulfill({ json: nextAnswer("voice") })
  })

  await page.getByRole("button", { name: "Record answer", exact: true }).click()
  await expect(live).toContainText(/heard \d+/)
  await page.waitForTimeout(600)
  await page.getByRole("button", { name: "Stop recording" }).click()
  await expect(live).toContainText("Em dùng Docker và PostgreSQL.")
  expect(seen[0].token).toBe("voice-test")
  expect(seen[0].chunks).toBeGreaterThan(0)
  expect(seen[0].eof).toBe(true)

  await page.getByRole("button", { name: "Send answer" }).click()
  await expect(page.getByText("Next question", { exact: true })).toBeVisible()
  expect(sent).toEqual([
    { text: "Em dùng Docker và PostgreSQL.", signature: "1.abc" },
  ])
  expect(uploads).toBe(0)
})

test("Re-record sends only the last live transcript", async ({ page }) => {
  await mockLive(page, [
    { final: { text: "First take", signature: "1.first" } },
    { final: { text: "Second take", signature: "1.second" } },
  ])
  await openVoice(page)
  const sent: unknown[] = []
  await page.route("**/api/v1/candidate/turns/turn-1/answer/live", (route) => {
    sent.push(route.request().postDataJSON())
    return route.fulfill({ json: nextAnswer("voice") })
  })
  const live = page.getByRole("region", { name: "Live transcript" })
  await recordAnswer(page, 600)
  await expect(live).toContainText("First take")
  await recordAnswer(page, 600, true)
  await expect(live).toContainText("Second take")
  await expect(live).not.toContainText("First take")
  await page.getByRole("button", { name: "Send answer" }).click()
  await expect(page.getByText("Next question", { exact: true })).toBeVisible()
  expect(sent).toEqual([{ text: "Second take", signature: "1.second" }])
})

for (const failure of [
  "unavailable",
  "no speech",
  "expired transcript",
] as const) {
  test(`Live transcript ${failure} falls back to the WAV`, async ({ page }) => {
    await mockLive(page, [
      failure === "unavailable"
        ? { open: "STT_UNAVAILABLE" }
        : failure === "no speech"
          ? { final: { text: "" } }
          : { final: { text: "Old text", signature: "1.old" } },
    ])
    await openVoice(page)
    let liveCalls = 0
    await page.route(
      "**/api/v1/candidate/turns/turn-1/answer/live",
      (route) => {
        liveCalls++
        return route.fulfill({
          status: 422,
          json: { detail: { code: "TRANSCRIPT_INVALID" } },
        })
      },
    )
    let uploads = 0
    await page.route("**/api/v1/candidate/turns/*/answer/voice", (route) => {
      uploads++
      return route.fulfill({ json: nextAnswer("voice") })
    })
    const live = page.getByRole("region", { name: "Live transcript" })
    await recordAnswer(page, 600)
    if (failure === "unavailable")
      await expect(live).toContainText("Live transcript unavailable")
    if (failure === "no speech")
      await expect(live).toContainText("No speech was heard")
    await page.getByRole("button", { name: "Send answer" }).click()
    await expect(page.getByText("Next question", { exact: true })).toBeVisible()
    expect(uploads).toBe(1)
    expect(liveCalls).toBe(failure === "expired transcript" ? 1 : 0)
  })
}

test("Failed sending keeps the recording for another try", async ({ page }) => {
  await openVoice(page)
  let calls = 0
  await page.route("**/api/v1/candidate/turns/*/answer/voice", (route) =>
    ++calls === 1
      ? route.abort()
      : route.fulfill({ json: nextAnswer("voice") }),
  )
  await recordAnswer(page)
  const send = page.getByRole("button", { name: "Send answer" })
  await send.click()
  await expect(page.getByRole("alert")).toContainText(
    "Could not send your answer",
  )
  await expect(page.getByTestId("interview-phase")).toHaveAttribute(
    "data-state",
    "review",
  )
  await send.click()
  await expect(page.getByText("Next question", { exact: true })).toBeVisible()
  expect(calls).toBe(2)
})

for (const reducedMotion of ["no-preference", "reduce"] as const)
  test(`The next question replaces the last one (motion: ${reducedMotion})`, async ({
    page,
  }) => {
    await page.emulateMedia({ reducedMotion })
    await page.setViewportSize({ width: 390, height: 844 })
    await openMock(page, { audio: true })
    await page.getByRole("button", { name: "Continue using text" }).click()
    await page.getByLabel("Type your answer").fill("My answer")
    await page.route("**/api/v1/candidate/turns/turn-1/answer/text", (route) =>
      route.fulfill({ json: nextAnswer("text") }),
    )
    await page.getByRole("button", { name: "Send answer" }).click()
    const phase = page.getByTestId("interview-phase")
    await expect(phase).toHaveAttribute("data-state", "done")
    // Its audio waits until the question has arrived.
    const next = page.getByRole("heading", { name: "Next question" })
    expect(
      await page
        .getByLabel("Question audio")
        .evaluateAll((all) =>
          all.every((audio) => !(audio as HTMLAudioElement).played.length),
        ),
    ).toBe(true)
    await expect(next).toBeInViewport()
    await expect(next).toBeFocused()
    await expect(phase).not.toHaveAttribute("data-state", "done")
    await expect(
      page.getByText("Explain how you solve a difficult problem."),
    ).toHaveCount(0)
    expect((await next.boundingBox())!.x).toBeGreaterThanOrEqual(0)
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(390)
    await expect
      .poll(() =>
        page
          .getByLabel("Question audio")
          .evaluate((audio: HTMLAudioElement) => audio.played.length),
      )
      .toBeGreaterThan(0)
  })
