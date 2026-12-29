import { useCallback, useEffect, useRef, useState } from "react"

import {
  type LiveFinal,
  type LiveState,
  LiveTranscript,
} from "@/lib/liveTranscript"
import { MicrophoneLevel } from "@/lib/microphoneLevel"
import { toWav16k } from "@/lib/wav"

type State =
  "idle" | "requesting" | "recording" | "converting" | "recorded" | "error"

/** Where to stream the recording for live speech to text (issue #111). */
export type LiveTarget = { token: string; turnId: string }

/**
 * Records an answer as WAV. With a `LiveTarget` the same microphone is also
 * streamed for live speech to text: `liveText` is what was heard so far and
 * `liveResult()` the signed final text, or null to send the WAV instead.
 */
export function useAnswerRecorder() {
  const [state, setState] = useState<State>("idle")
  const [blob, setBlob] = useState<Blob | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [liveText, setLiveText] = useState("")
  const [liveState, setLiveState] = useState<LiveState | "off">("off")
  const generation = useRef(0)
  const stream = useRef<MediaStream | null>(null)
  const recorder = useRef<MediaRecorder | null>(null)
  const live = useRef<LiveTranscript | null>(null)
  const level = useRef<MicrophoneLevel | null>(null)
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null)

  const discardLive = useCallback(() => {
    live.current?.close()
    live.current = null
    setLiveText("")
    setLiveState("off")
  }, [])

  const release = useCallback(() => {
    if (timer.current) clearTimeout(timer.current)
    timer.current = null
    level.current?.close()
    level.current = null
    const current = recorder.current
    recorder.current = null
    if (current) {
      current.ondataavailable = null
      current.onstop = null
      current.onerror = null
      if (current.state !== "inactive") current.stop()
    }
    for (const track of stream.current?.getTracks() ?? []) {
      track.onended = null
      track.stop()
    }
    stream.current = null
  }, [])

  const clear = useCallback(() => {
    generation.current++
    release()
    discardLive()
    setBlob(null)
    setError(null)
    setState("idle")
  }, [release, discardLive])

  useEffect(
    () => () => {
      generation.current++
      release()
      live.current?.close()
    },
    [release],
  )

  const stop = useCallback(() => {
    if (recorder.current?.state !== "recording") return
    live.current?.stop()
    recorder.current.stop()
  }, [])

  const record = async (target?: LiveTarget) => {
    const id = ++generation.current
    release()
    discardLive()
    setBlob(null)
    setError(null)
    setState("requesting")
    const fail = () => {
      if (id !== generation.current) return
      generation.current++
      release()
      discardLive()
      setState("error")
      setError("Cannot record from your microphone. You can answer using text.")
    }
    try {
      if (
        !navigator.mediaDevices?.getUserMedia ||
        typeof MediaRecorder === "undefined"
      )
        throw new Error("Unavailable")
      const acquired = await navigator.mediaDevices.getUserMedia({
        audio: true,
        video: false,
      })
      if (id !== generation.current) {
        for (const track of acquired.getTracks()) track.stop()
        return
      }
      stream.current = acquired
      if (
        !acquired.getAudioTracks().some((track) => track.readyState === "live")
      )
        throw new Error("No microphone")
      const current = new MediaRecorder(acquired)
      recorder.current = current
      level.current = new MicrophoneLevel(acquired)
      if (target) {
        const transcript = new LiveTranscript(
          target.token,
          target.turnId,
          (text) => {
            if (id === generation.current) setLiveText(text)
          },
          (next) => {
            if (id === generation.current) setLiveState(next)
          },
        )
        live.current = transcript
        void transcript.start(acquired)
      }
      const chunks: Blob[] = []
      let bytes = 0
      current.ondataavailable = (event) => {
        if (id !== generation.current) return
        bytes += event.data.size
        if (bytes > 10 * 1024 * 1024) {
          fail()
          return
        }
        if (event.data.size) chunks.push(event.data)
      }
      current.onerror = fail
      for (const track of acquired.getAudioTracks()) track.onended = fail
      current.onstop = async () => {
        if (id !== generation.current) return
        const recording = new Blob(chunks, { type: current.mimeType })
        release()
        setState("converting")
        try {
          const { wav } = await toWav16k(recording)
          if (id !== generation.current) return
          if (wav.size <= 44 || wav.size > 10 * 1024 * 1024)
            throw new Error("Invalid recording")
          setBlob(wav)
          setState("recorded")
        } catch {
          fail()
        }
      }
      current.start(1000)
      setState("recording")
      // 300 seconds of 16 kHz PCM is below the API's 10 MB limit.
      timer.current = setTimeout(stop, 300_000)
    } catch {
      fail()
    }
  }

  const getLevel = useCallback(() => level.current?.read() ?? 0, [])

  return {
    state,
    blob,
    error,
    record,
    clear,
    stop,
    liveText,
    liveState,
    /** How loud the microphone is now, from 0 to 1. */
    getLevel,
    liveResult: (): Promise<LiveFinal | null> =>
      live.current?.result ?? Promise.resolve(null),
  }
}
