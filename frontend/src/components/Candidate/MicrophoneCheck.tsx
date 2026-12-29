import { AxiosError } from "axios"
import { useCallback, useEffect, useRef, useState } from "react"

import type { CandidateSessionAccess } from "@/client"
import { CameraCheck } from "@/components/Candidate/CameraCheck"
import { Title } from "@/components/Candidate/parts"
import { Button } from "@/components/ui/button"
import { useCameraCheck } from "@/hooks/useCameraCheck"
import { useMicrophoneCheck } from "@/hooks/useMicrophoneCheck"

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
  // The connection box stays hidden until a check fails.
  const [connectionFailed, setConnectionFailed] = useState(false)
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
    try {
      const session = await checkConnection(controller.signal)
      if (id !== attempt.current) return null
      if (controller.signal.aborted) throw new Error("Connection timed out")
      if (session.access_state !== "ready")
        throw new Error("Session unavailable")
      setConnection("ready")
      setConnectionFailed(false)
      return session
    } catch (cause) {
      if (id !== attempt.current) return null
      setConnection("error")
      setConnectionFailed(true)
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
      setConnectionFailed(true)
      setConnectionError(
        "You are offline. Reconnect and check the connection again.",
      )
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
    if (mode === "voice" && !microphoneReady.current) return
    onStart?.(mode)
  }

  return (
    <>
      <Title>{requireCamera ? "Device check" : "Microphone check"}</Title>
      {requireCamera && <CameraCheck camera={camera} enable={enable} />}
      <section
        className="flex flex-col gap-4 rounded-lg border p-4"
        aria-label="Microphone"
      >
        {requireCamera && <h2 className="font-medium">Microphone</h2>}
        <p className="text-sm text-muted-foreground">
          This test stays on your device.
        </p>
        {mic.permission === "denied" && (
          <p className="text-sm">Microphone permission: Blocked</p>
        )}
        <p className="text-sm empty:hidden" role="status">
          {mic.state === "requesting"
            ? "Waiting for microphone permission…"
            : mic.state === "recording"
              ? "Recording for 3 seconds. Say a few words…"
              : mic.state === "recorded"
                ? "Play it back to check the sound."
                : null}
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
            void mic.record()
          }}
        >
          {mic.state === "recorded"
            ? "Record again"
            : mic.state === "error"
              ? "Retry microphone"
              : "Test microphone"}
        </Button>
        {busy && (
          <Button variant="outline" onClick={mic.cancel}>
            Cancel recording
          </Button>
        )}
      </section>
      <p role="status" className="sr-only">
        Connection:{" "}
        {connection === "checking"
          ? "Checking…"
          : connection === "ready"
            ? "Ready"
            : "Failed"}
      </p>
      {connectionFailed && (
        <section
          className="flex flex-col gap-4 rounded-lg border p-4"
          aria-label="Connection"
        >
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
            {connection === "checking"
              ? "Checking connection…"
              : "Retry connection"}
          </Button>
        </section>
      )}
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
    </>
  )
}
