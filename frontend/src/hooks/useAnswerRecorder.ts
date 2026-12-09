import { useCallback, useEffect, useRef, useState } from "react"

import { toWav16k } from "@/lib/wav"

type State =
  | "idle"
  | "requesting"
  | "recording"
  | "converting"
  | "recorded"
  | "error"

export function useAnswerRecorder() {
  const [state, setState] = useState<State>("idle")
  const [blob, setBlob] = useState<Blob | null>(null)
  const [error, setError] = useState<string | null>(null)
  const generation = useRef(0)
  const stream = useRef<MediaStream | null>(null)
  const recorder = useRef<MediaRecorder | null>(null)
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null)

  const release = useCallback(() => {
    if (timer.current) clearTimeout(timer.current)
    timer.current = null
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
    setBlob(null)
    setError(null)
    setState("idle")
  }, [release])

  useEffect(
    () => () => {
      generation.current++
      release()
    },
    [release],
  )

  const record = async () => {
    const id = ++generation.current
    release()
    setBlob(null)
    setError(null)
    setState("requesting")
    const fail = () => {
      if (id !== generation.current) return
      generation.current++
      release()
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
      timer.current = setTimeout(() => {
        if (current.state === "recording") current.stop()
      }, 300_000)
    } catch {
      fail()
    }
  }

  return {
    state,
    blob,
    error,
    record,
    clear,
    stop: () => {
      if (recorder.current?.state === "recording") recorder.current.stop()
    },
  }
}
