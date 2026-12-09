import { useCallback, useEffect, useRef, useState } from "react"

type Permission = "prompt" | "granted" | "denied" | "unavailable"
type RecordingState = "idle" | "requesting" | "recording" | "recorded" | "error"

function microphoneError(error: unknown) {
  if (error instanceof DOMException) {
    if (error.name === "NotAllowedError" || error.name === "SecurityError") {
      return "Microphone access is blocked. Allow it in your browser settings and try again."
    }
    if (error.name === "NotFoundError")
      return "No microphone was found. Connect one and try again."
    if (error.name === "NotReadableError")
      return "The microphone is busy or unavailable. Close other apps using it and try again."
  }
  return "Could not record from your microphone. Check the device and try again."
}

export function useMicrophoneCheck() {
  const [permission, setPermission] = useState<Permission>("prompt")
  const [state, setState] = useState<RecordingState>("idle")
  const [error, setError] = useState<string | null>(null)
  const [recordingUrl, setRecordingUrl] = useState<string | null>(null)
  const generation = useRef(0)
  const stream = useRef<MediaStream | null>(null)
  const recorder = useRef<MediaRecorder | null>(null)
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const url = useRef<string | null>(null)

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

  const clearRecording = useCallback(() => {
    if (url.current) URL.revokeObjectURL(url.current)
    url.current = null
    setRecordingUrl(null)
  }, [])

  const cancel = useCallback(() => {
    generation.current++
    release()
    clearRecording()
    setError(null)
    setState("idle")
  }, [clearRecording, release])

  useEffect(() => {
    let active = true
    let status: PermissionStatus | undefined
    if (
      !navigator.mediaDevices?.getUserMedia ||
      typeof MediaRecorder === "undefined"
    ) {
      setPermission("unavailable")
      setError(
        "Microphone recording is unavailable. Open this link in a supported browser using HTTPS or localhost.",
      )
      setState("error")
    } else {
      // Some browsers support recording without implementing this permission query.
      void navigator.permissions
        ?.query({ name: "microphone" as PermissionName })
        .then((result) => {
          if (!active) return
          status = result
          const update = () => {
            setPermission(result.state)
            if (
              result.state === "denied" ||
              (result.state !== "granted" && (url.current || stream.current))
            ) {
              generation.current++
              release()
              clearRecording()
              setError(
                "Microphone permission is no longer available. Allow it in your browser settings and try again.",
              )
              setState("error")
            }
          }
          result.onchange = update
          update()
        })
        .catch(() => {
          // getUserMedia remains the source of truth when the query is unsupported.
        })
    }
    return () => {
      active = false
      generation.current++
      if (status) status.onchange = null
      release()
      if (url.current) URL.revokeObjectURL(url.current)
      url.current = null
    }
  }, [clearRecording, release])

  const record = useCallback(async () => {
    const attempt = ++generation.current
    release()
    clearRecording()
    setError(null)
    if (
      !navigator.mediaDevices?.getUserMedia ||
      typeof MediaRecorder === "undefined"
    ) {
      setPermission("unavailable")
      setState("error")
      setError(
        "Microphone recording is unavailable. Open this link in a supported browser using HTTPS or localhost.",
      )
      return
    }
    setState("requesting")
    const fail = (cause: unknown) => {
      if (attempt !== generation.current) return
      generation.current++
      release()
      if (cause instanceof DOMException && cause.name === "NotAllowedError")
        setPermission("denied")
      setError(microphoneError(cause))
      setState("error")
    }
    try {
      const acquired = await navigator.mediaDevices.getUserMedia({
        audio: true,
        video: false,
      })
      if (attempt !== generation.current) {
        for (const track of acquired.getTracks()) track.stop()
        return
      }
      stream.current = acquired
      if (
        !acquired.getAudioTracks().some((track) => track.readyState === "live")
      ) {
        throw new DOMException("No microphone", "NotFoundError")
      }
      setPermission("granted")
      const current = new MediaRecorder(acquired)
      recorder.current = current
      const chunks: Blob[] = []
      current.ondataavailable = (event) => {
        if (event.data.size) chunks.push(event.data)
      }
      current.onerror = () => fail(new Error("Recording failed"))
      for (const track of acquired.getAudioTracks()) {
        track.onended = () =>
          fail(new DOMException("Device disconnected", "NotReadableError"))
      }
      current.onstop = () => {
        if (attempt !== generation.current) return
        const blob = new Blob(chunks, {
          type: current.mimeType || chunks[0]?.type,
        })
        release()
        if (!blob.size) {
          fail(new Error("Empty recording"))
          return
        }
        url.current = URL.createObjectURL(blob)
        setRecordingUrl(url.current)
        setState("recorded")
      }
      current.start()
      setState("recording")
      timer.current = setTimeout(() => {
        if (attempt !== generation.current) return
        try {
          current.stop()
        } catch (cause) {
          fail(cause)
        }
      }, 3000)
    } catch (cause) {
      fail(cause)
    }
  }, [clearRecording, release])

  return { permission, state, error, recordingUrl, record, cancel }
}
