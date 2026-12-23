import { AxiosError } from "axios"
import { useCallback, useEffect, useRef, useState } from "react"

import type { CandidateSessionAccess } from "@/client"
import { CameraCheck } from "@/components/Candidate/CameraCheck"
import { Title } from "@/components/Candidate/parts"
import { Button } from "@/components/ui/button"
import { useCameraCheck } from "@/hooks/useCameraCheck"
import { useMicrophoneCheck } from "@/hooks/useMicrophoneCheck"

const permissionLabels = {
  prompt: "Not granted yet",
  granted: "Allowed",
  denied: "Blocked",
  unavailable: "Unavailable",
}

export function MicrophoneCheck({
  requireCamera,
  checkConnection,
  onStart,
  starting = false,
}: {
  requireCamera: boolean
  checkConnection: (signal: AbortSignal) => Promise<CandidateSessionAccess>
  // Starting a session belongs to the interview flow, not to the device check.
  onStart?: (mode: "voice" | "text") => void
  starting?: boolean
}) {
  const { camera, enable, isLive } = useCameraCheck(requireCamera)
  const mic = useMicrophoneCheck()
  const [connection, setConnection] = useState<"checking" | "ready" | "error">(
    "checking",
  )
  const [connectionError, setConnectionError] = useState<string | null>(null)
  const [checked, setChecked] = useState(false)
  const attempt = useRef(0)
  const pending = useRef<AbortController | null>(null)
  const microphoneReady = useRef(false)
  microphoneReady.current = mic.state === "recorded"
  const playback = useRef<HTMLAudioElement | null>(null)

  useEffect(() => {
    if (!mic.recordingUrl) return
    const audio = playback.current
    return () => audio?.pause()
  }, [mic.recordingUrl])

  const verifyConnection = useCallback(async () => {
    const id = ++attempt.current
    pending.current?.abort()
    const controller = new AbortController()
    pending.current = controller
    const timeout = setTimeout(() => controller.abort(), 8000)
    setConnection("checking")
    setConnectionError(null)
    setChecked(false)
    try {
      const session = await checkConnection(controller.signal)
      if (id !== attempt.current) return null
      if (controller.signal.aborted) throw new Error("Connection timed out")
      if (session.access_state !== "ready")
        throw new Error("Session unavailable")
      setConnection("ready")
      return session
    } catch (cause) {
      if (id !== attempt.current) return null
      setConnection("error")
      setConnectionError(
        cause instanceof AxiosError && cause.response?.status === 401
          ? "This link is no longer valid. Contact HR for a new link."
          : "Cannot reach the interview. Check your connection and try again.",
      )
      return null
    } finally {
      clearTimeout(timeout)
      if (id === attempt.current) pending.current = null
    }
  }, [checkConnection])

  useEffect(() => {
    void verifyConnection()
    const offline = () => {
      attempt.current++
      pending.current?.abort()
      setConnection("error")
      setConnectionError(
        "You are offline. Reconnect and check the connection again.",
      )
      setChecked(false)
    }
    window.addEventListener("offline", offline)
    return () => {
      attempt.current++
      pending.current?.abort()
      window.removeEventListener("offline", offline)
    }
  }, [verifyConnection])

  const busy = mic.state === "requesting" || mic.state === "recording"
  const canStart =
    connection === "ready" && (!requireCamera || camera.state === "ready")
  const ready = mic.state === "recorded" && canStart

  async function start(mode: "voice" | "text") {
    const session = await verifyConnection()
    if (!session || (session.require_camera === true && !isLive())) return
    if (mode === "voice") {
      if (!microphoneReady.current) return
      setChecked(true)
    }
    onStart?.(mode)
  }

  return (
    <>
      <Title>{requireCamera ? "Device check" : "Microphone check"}</Title>
      {requireCamera && <CameraCheck camera={camera} enable={enable} />}
      <p className="text-sm text-muted-foreground">
        Record a short sample and play it back to check that you can be heard.
        Your test recording stays on this device and is discarded when you
        leave.
      </p>
      <section
        className="flex flex-col gap-4 rounded-lg border p-4"
        aria-label="Microphone"
      >
        <p className="text-sm">
          Microphone permission:{" "}
          <strong>{permissionLabels[mic.permission]}</strong>
        </p>
        <p className="text-sm" role="status">
          {mic.state === "requesting"
            ? "Waiting for microphone permission…"
            : mic.state === "recording"
              ? "Recording for 3 seconds. Say a few words…"
              : mic.state === "recorded"
                ? "Test recording complete. Play it back to check the sound."
                : "A short test recording is required."}
        </p>
        {mic.error && (
          <p role="alert" className="text-sm text-destructive">
            {mic.error}
          </p>
        )}
        {mic.recordingUrl && (
          // A microphone sample has no scripted transcript to caption.
          // biome-ignore lint/a11y/useMediaCaption: audio is the candidate's own local microphone test
          <audio
            ref={playback}
            aria-label="Test recording playback"
            className="w-full min-w-0"
            controls
            src={mic.recordingUrl}
          />
        )}
        <Button
          variant="outline"
          disabled={busy || mic.permission === "unavailable"}
          onClick={() => {
            setChecked(false)
            void mic.record()
          }}
        >
          {mic.state === "recorded"
            ? "Record again"
            : mic.state === "error"
              ? "Retry microphone"
              : "Record a 3-second sample"}
        </Button>
        {busy && (
          <Button variant="outline" onClick={mic.cancel}>
            Cancel recording
          </Button>
        )}
      </section>
      <section
        className="flex flex-col gap-4 rounded-lg border p-4"
        aria-label="Connection"
      >
        <p className="text-sm" role="status">
          Connection:{" "}
          {connection === "checking"
            ? "Checking…"
            : connection === "ready"
              ? "API reachable"
              : "Failed"}
        </p>
        {connectionError && (
          <p role="alert" className="text-sm text-destructive">
            {connectionError}
          </p>
        )}
        <Button
          variant="outline"
          disabled={connection === "checking"}
          onClick={() => void verifyConnection()}
        >
          Retry connection
        </Button>
      </section>
      <Button
        size="lg"
        disabled={!ready || starting}
        onClick={() => void start("voice")}
      >
        {starting ? "Starting interview…" : "Start interview"}
      </Button>
      <Button
        variant="outline"
        disabled={!canStart || starting || busy}
        onClick={() => void start("text")}
      >
        Continue using text
      </Button>
      {checked && mic.state === "recorded" && (
        <p role="status" className="text-sm">
          Microphone and connection checks passed.
        </p>
      )}
    </>
  )
}
