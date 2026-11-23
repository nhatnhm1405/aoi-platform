import { useCallback, useEffect, useRef, useState } from "react"

import { DevAiService, type StepTiming } from "@/client"
import { liveQuestions, liveSampleAnswers, MAX_FOLLOW_UPS } from "./mock"
import { toWav16k } from "./wav"

/**
 * Live mode of the interview prototype (issue #51): real microphone, real
 * Gemini through the development-only `/dev/ai` endpoints, and a timing row
 * for every request. Fake questions only; nothing is stored.
 */

export type LivePhase =
  | "idle"
  | "speaking"
  | "listening"
  | "recording"
  | "review"
  | "thinking"
  | "done"

export type TimingRow = {
  id: number
  kind: "tts" | "answer"
  label: string
  // Length of the recorded answer, for "answer" rows.
  audioSeconds?: number
  steps: StepTiming[]
  // Time spent on the server (AI calls), as reported by the API.
  serverMs?: number
  // Who was asked to speak, for "tts" rows.
  ttsProvider?: string
  // Time the person waited in the browser: conversion, upload, server.
  waitMs: number
  // From pressing Submit to hearing the next question (answer + TTS).
  untilNextQuestionMs?: number
  note?: string
}

type HistoryTurn = {
  question_text: string
  answer_text: string
  is_follow_up: boolean
}

function errorText(error: unknown): string {
  if (error instanceof Error) return error.message
  return String(error)
}

export function useLiveInterview() {
  const [phase, setPhase] = useState<LivePhase>("idle")
  const [question, setQuestion] = useState(liveQuestions[0])
  const [baseIndex, setBaseIndex] = useState(0)
  const [isFollowUp, setIsFollowUp] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [rows, setRows] = useState<TimingRow[]>([])
  const [recordedSeconds, setRecordedSeconds] = useState(0)
  // Text of the sample answer used instead of the microphone, if any.
  const [sampleText, setSampleText] = useState<string | null>(null)

  const followUps = useRef(0)
  const history = useRef<HistoryTurn[]>([])
  const recorder = useRef<MediaRecorder | null>(null)
  const recording = useRef<Blob | null>(null)
  const recordStart = useRef(0)
  const player = useRef<HTMLAudioElement | null>(null)
  const nextId = useRef(1)

  const addRow = useCallback((row: Omit<TimingRow, "id">) => {
    const id = nextId.current++
    setRows((current) => [...current, { ...row, id }])
  }, [])

  // Stop the microphone and any audio when leaving the page or live mode.
  useEffect(
    () => () => {
      recorder.current?.stream.getTracks().forEach((track) => {
        track.stop()
      })
      player.current?.pause()
    },
    [],
  )

  const speak = useCallback(
    async (text: string, label: string, answerWaitMs?: number) => {
      setPhase("speaking")
      const started = performance.now()
      try {
        const { data } = await DevAiService.aiSpeak({ body: { text } })
        const waitMs = Math.round(performance.now() - started)
        addRow({
          kind: "tts",
          label,
          steps: [data.timing],
          serverMs: data.timing.ms,
          ttsProvider: data.tts_provider,
          waitMs,
          untilNextQuestionMs:
            answerWaitMs === undefined ? undefined : answerWaitMs + waitMs,
          note: data.timing.ok
            ? undefined
            : "TTS failed: question shown as text",
        })
        if (!data.audio_base64) {
          setPhase("listening")
          return
        }
        const audio = new Audio(
          `data:${data.mime_type};base64,${data.audio_base64}`,
        )
        player.current = audio
        audio.onended = () => setPhase("listening")
        audio.onerror = () => setPhase("listening")
        await audio.play()
      } catch (error) {
        addRow({
          kind: "tts",
          label,
          steps: [],
          waitMs: Math.round(performance.now() - started),
          note: `Request failed: ${errorText(error)}`,
        })
        setPhase("listening")
      }
    },
    [addRow],
  )

  const start = useCallback(() => {
    setMessage(null)
    void speak(liveQuestions[0], "Q1 · question")
  }, [speak])

  const record = useCallback(async () => {
    setMessage(null)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const chunks: Blob[] = []
      const media = new MediaRecorder(stream)
      media.ondataavailable = (event) => chunks.push(event.data)
      media.onstop = () => {
        stream.getTracks().forEach((track) => {
          track.stop()
        })
        recording.current = new Blob(chunks, { type: media.mimeType })
        setSampleText(null)
        setRecordedSeconds(
          Math.round((performance.now() - recordStart.current) / 1000),
        )
        setPhase("review")
      }
      recorder.current = media
      recordStart.current = performance.now()
      media.start()
      setPhase("recording")
    } catch (error) {
      setMessage(`Microphone unavailable: ${errorText(error)}`)
    }
  }, [])

  const stop = useCallback(() => recorder.current?.stop(), [])

  // A quiet stand-in for the microphone: the sample text is turned into audio
  // (not played), then submitted and transcribed like a recording.
  const prepareSample = useCallback(async () => {
    setMessage(null)
    setPhase("thinking")
    const text = liveSampleAnswers[baseIndex][followUps.current]
    try {
      const { data } = await DevAiService.aiSpeak({ body: { text } })
      if (!data.audio_base64) throw new Error("no audio")
      const audio = await fetch(
        `data:${data.mime_type};base64,${data.audio_base64}`,
      )
      recording.current = await audio.blob()
      setSampleText(text)
      setPhase("review")
    } catch (error) {
      setMessage(`Sample answer unavailable: ${errorText(error)}`)
      setPhase("listening")
    }
  }, [baseIndex])

  const retry = useCallback(() => {
    recording.current = null
    setPhase("listening")
  }, [])

  const submit = useCallback(async () => {
    const blob = recording.current
    if (!blob) return
    setPhase("thinking")
    const label = `Q${baseIndex + 1}${isFollowUp ? ` · follow-up ${followUps.current}` : ""} · answer`
    const started = performance.now()
    try {
      const { wav, seconds } = await toWav16k(blob)
      const nextBase = liveQuestions[baseIndex + 1] ?? ""
      const { data } = await DevAiService.aiTurn({
        body: {
          audio: new File([wav], "answer.wav", { type: "audio/wav" }),
          question,
          base_question: liveQuestions[baseIndex],
          history: JSON.stringify(history.current),
          is_follow_up: isFollowUp,
          can_follow_up: followUps.current < MAX_FOLLOW_UPS,
          next_base_question: nextBase,
        },
      })
      const waitMs = Math.round(performance.now() - started)
      const failed = data.timings.find((t) => !t.ok)
      addRow({
        kind: "answer",
        label,
        audioSeconds: Math.round(seconds * 10) / 10,
        steps: data.timings,
        serverMs: data.total_ms,
        waitMs,
        note:
          data.transcript === null
            ? "STT failed: re-record"
            : data.transcript === ""
              ? "No speech heard: re-record"
              : `${sampleText ? "Sample answer. " : ""}${failed ? `${failed.step} failed, fallback used. ` : ""}Heard: ${data.transcript}`,
      })

      if (!data.transcript) {
        setMessage(
          data.transcript === null
            ? "Speech to text failed. Please record again."
            : "No speech was heard. Please record again.",
        )
        setPhase("listening")
        return
      }
      history.current.push({
        question_text: question,
        answer_text: data.transcript,
        is_follow_up: isFollowUp,
      })
      recording.current = null
      if (data.next_question === null) {
        setPhase("done")
        return
      }
      if (data.is_follow_up) {
        followUps.current += 1
        setIsFollowUp(true)
      } else {
        followUps.current = 0
        history.current = []
        setIsFollowUp(false)
        setBaseIndex((i) => i + 1)
      }
      setQuestion(data.next_question)
      const nextLabel = data.is_follow_up
        ? `Q${baseIndex + 1} · follow-up ${followUps.current}`
        : `Q${baseIndex + 2} · question`
      await speak(data.next_question, nextLabel, waitMs)
    } catch (error) {
      addRow({
        kind: "answer",
        label,
        steps: [],
        waitMs: Math.round(performance.now() - started),
        note: `Request failed: ${errorText(error)}`,
      })
      setMessage("The request failed. You can submit again or re-record.")
      setPhase("review")
    }
  }, [addRow, baseIndex, isFollowUp, question, sampleText, speak])

  return {
    phase,
    question,
    baseIndex,
    total: liveQuestions.length,
    message,
    rows,
    recordedSeconds,
    sampleText,
    start,
    record,
    stop,
    prepareSample,
    retry,
    submit,
  }
}
