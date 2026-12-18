import { useCallback, useEffect, useRef, useState } from "react"

import { DevAiService } from "@/client"
import { toWav16k } from "../wav"
import { PCM_PROCESSOR, pcmWorkletUrl } from "./pcmWorklet"

/**
 * Live transcript next to Gemini STT (issue #85, development only). One
 * microphone stream feeds two branches:
 * - live: AudioWorklet -> 16 kHz PCM -> WebSocket /dev/stt/live -> every
 *   engine of the livestt service (vosk, sherpa) on the same audio;
 * - Gemini: MediaRecorder -> WAV -> POST /dev/ai/turn (STT only).
 * Nothing is stored.
 */

export type LiveSttPhase = "idle" | "starting" | "recording" | "finishing"

/** What one live engine shows while the candidate speaks. */
export type LiveView = {
  detail?: string
  segments: string[]
  partial: string
}

export type LiveResult = {
  detail?: string
  text: string | null
  // From Start to the first words, and from Stop to the final text.
  firstMs?: number
  afterStopMs?: number
}

export type LiveSttRow = {
  id: number
  question: string
  audioSeconds: number
  live: Record<string, LiveResult>
  gemini: string | null
  // From Stop to the Gemini transcript in the browser, and STT on the server.
  geminiAfterStopMs?: number
  geminiServerMs?: number
  note?: string
}

type LiveMessage =
  | {
      type: "partial" | "segment" | "final"
      engine: string
      text: string
    }
  | { type: "info"; engine: string; detail: string }
  // With "engine" only that engine failed; the others go on.
  | { type: "error"; code: string; engine?: string }

type EngineState = {
  detail?: string
  segments: string[]
  firstMs?: number
  finalAt?: number
}

const LIVE_PATH = "/api/v1/dev/stt/live"
// Whisper decodes each sentence after it ends, which can lag on the CPU.
// gemini-live (Gemini Live API) runs only with AI_PROVIDER=gemini.
const LIVE_TIMEOUT_MS = 60000

function liveUrl(): string {
  const base = import.meta.env.VITE_API_URL || window.location.origin
  const url = new URL(LIVE_PATH, base)
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:"
  return url.toString()
}

function errorText(error: unknown): string {
  return error instanceof Error ? error.message : String(error)
}

type Take = {
  question: string
  started: number
  engines: Map<string, EngineState>
  stream: MediaStream
  context: AudioContext
  node: AudioWorkletNode
  socket: WebSocket
  recorder: MediaRecorder
  chunks: Blob[]
  // Settles when every engine sent its final text, or the socket ended.
  liveDone: Promise<string | undefined>
}

export function useLiveStt() {
  const [phase, setPhase] = useState<LiveSttPhase>("idle")
  const [views, setViews] = useState<Record<string, LiveView>>({})
  const [error, setError] = useState<string | null>(null)
  const [rows, setRows] = useState<LiveSttRow[]>([])
  const take = useRef<Take | null>(null)
  const nextId = useRef(1)

  const release = useCallback((current: Take) => {
    current.stream.getTracks().forEach((track) => {
      track.stop()
    })
    current.node.disconnect()
    void current.context.close()
    if (current.socket.readyState <= WebSocket.OPEN) current.socket.close()
  }, [])

  // Stop the microphone when leaving the page.
  useEffect(
    () => () => {
      if (take.current) release(take.current)
    },
    [release],
  )

  const start = useCallback(async (question: string) => {
    setError(null)
    setViews({})
    setPhase("starting")
    let stream: MediaStream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch (err) {
      setError(`Microphone: ${errorText(err)}`)
      setPhase("idle")
      return
    }
    const context = new AudioContext()
    const url = pcmWorkletUrl()
    try {
      await context.audioWorklet.addModule(url)
    } finally {
      URL.revokeObjectURL(url)
    }
    const node = new AudioWorkletNode(context, PCM_PROCESSOR)
    context.createMediaStreamSource(stream).connect(node)

    const socket = new WebSocket(liveUrl())
    socket.binaryType = "arraybuffer"
    const waiting: ArrayBuffer[] = []
    const engines = new Map<string, EngineState>()
    let resolveLive: (note?: string) => void = () => {}
    const liveDone = new Promise<string | undefined>((resolve) => {
      resolveLive = resolve
    })
    const started = performance.now()

    const recorder = new MediaRecorder(stream)
    const current: Take = {
      question,
      started,
      engines,
      stream,
      context,
      node,
      socket,
      recorder,
      chunks: [],
      liveDone,
    }

    const show = (engine: string, partial: string) => {
      const state = engines.get(engine)
      if (!state) return
      setViews((views) => ({
        ...views,
        [engine]: {
          detail: state.detail,
          segments: [...state.segments],
          partial,
        },
      }))
    }

    node.port.onmessage = (event: MessageEvent<ArrayBuffer | string>) => {
      if (event.data === "flushed") {
        if (socket.readyState === WebSocket.OPEN) socket.send("eof")
        return
      }
      if (typeof event.data === "string") return
      if (socket.readyState === WebSocket.OPEN) socket.send(event.data)
      else if (socket.readyState === WebSocket.CONNECTING)
        waiting.push(event.data)
    }
    socket.onopen = () => {
      // Context for whisper, sent before any audio.
      socket.send(JSON.stringify({ question }))
      for (const chunk of waiting.splice(0)) socket.send(chunk)
    }
    socket.onmessage = (event: MessageEvent<string>) => {
      const message = JSON.parse(event.data) as LiveMessage
      const engine = message.engine
      if (engine === undefined) {
        // Only errors of the whole live transcript come without an engine.
        if (message.type === "error") {
          setError(`Live transcript: ${message.code}`)
          resolveLive(`Live: ${message.code}`)
        }
        return
      }
      const state = engines.get(engine) ?? { segments: [] }
      engines.set(engine, state)
      if (message.type === "info") {
        state.detail = message.detail
        show(engine, "")
        return
      }
      if (message.type === "error") {
        state.detail = `${state.detail ?? engine} · error: ${message.code}`
        state.finalAt = performance.now()
        show(engine, "")
        if ([...engines.values()].every((s) => s.finalAt !== undefined)) {
          resolveLive()
        }
        return
      }
      if (message.text && state.firstMs === undefined) {
        state.firstMs = Math.round(performance.now() - started)
      }
      if (message.type === "partial") {
        show(engine, message.text)
        return
      }
      if (message.text) state.segments.push(message.text)
      if (message.type === "final") state.finalAt = performance.now()
      show(engine, "")
      if ([...engines.values()].every((s) => s.finalAt !== undefined)) {
        resolveLive()
      }
    }
    socket.onclose = () => resolveLive()
    socket.onerror = () => setError("Live transcript: cannot connect")

    recorder.ondataavailable = (event) => current.chunks.push(event.data)
    recorder.start()
    take.current = current
    setPhase("recording")
  }, [])

  const stop = useCallback(async () => {
    const current = take.current
    if (!current) return
    take.current = null
    setPhase("finishing")
    const stopped = performance.now()

    const recorded = new Promise<Blob>((resolve) => {
      current.recorder.onstop = () =>
        resolve(new Blob(current.chunks, { type: current.recorder.mimeType }))
    })
    current.recorder.stop()
    // The worklet sends what is left, then "flushed" makes us send "eof".
    current.node.port.postMessage("flush")

    const gemini = (async () => {
      const { wav, seconds } = await toWav16k(await recorded)
      const { data } = await DevAiService.aiTurn({
        body: {
          audio: new File([wav], "answer.wav", { type: "audio/wav" }),
          question: current.question,
          base_question: current.question,
          can_follow_up: false,
        },
      })
      const stt = data.timings.find((step) => step.step === "transcribe")
      return {
        seconds,
        text: data.transcript,
        at: performance.now(),
        serverMs: stt?.ms,
      }
    })()

    const timeout = new Promise<string>((resolve) =>
      setTimeout(() => resolve("Live: no final text"), LIVE_TIMEOUT_MS),
    )
    const [live, google] = await Promise.allSettled([
      Promise.race([current.liveDone, timeout]),
      gemini,
    ])
    release(current)

    const notes: string[] = []
    if (live.status === "fulfilled" && live.value) notes.push(live.value)
    const row: LiveSttRow = {
      id: nextId.current++,
      question: current.question,
      audioSeconds: (stopped - current.started) / 1000,
      live: {},
      gemini: null,
    }
    for (const [engine, state] of current.engines) {
      const done = state.finalAt !== undefined
      row.live[engine] = {
        detail: state.detail,
        text: done ? state.segments.join(" ") : null,
        firstMs: state.firstMs,
        afterStopMs: done
          ? Math.round((state.finalAt ?? stopped) - stopped)
          : undefined,
      }
    }
    if (google.status === "fulfilled") {
      row.audioSeconds = google.value.seconds
      row.gemini = google.value.text
      row.geminiAfterStopMs = Math.round(google.value.at - stopped)
      row.geminiServerMs = google.value.serverMs
      if (google.value.text === null) notes.push("Gemini: STT failed")
    } else {
      notes.push(`Gemini: ${errorText(google.reason)}`)
    }
    if (notes.length) row.note = notes.join("; ")
    setRows((rows) => [row, ...rows])
    setPhase("idle")
  }, [release])

  return { phase, views, error, rows, start, stop }
}
