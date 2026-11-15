import { createFileRoute, Link } from "@tanstack/react-router"
import { Check, Loader2, X } from "lucide-react"
import { useCallback, useEffect, useRef, useState } from "react"

import { session } from "@/components/Prototype/mock"
import { Screen, Title } from "@/components/Prototype/parts"
import { Button } from "@/components/ui/button"

export const Route = createFileRoute("/prototype/check")({
  component: DeviceCheck,
})

type Status = "checking" | "ok" | "failed"

function useDeviceCheck(withCamera: boolean) {
  const [mic, setMic] = useState<Status>("checking")
  const [cam, setCam] = useState<Status>(withCamera ? "checking" : "ok")
  const [stream, setStream] = useState<MediaStream | null>(null)
  const [attempt, setAttempt] = useState(0)

  // biome-ignore lint/correctness/useExhaustiveDependencies: attempt re-runs the check on retry
  useEffect(() => {
    let active = true
    let acquired: MediaStream | null = null
    setMic("checking")
    if (withCamera) setCam("checking")

    navigator.mediaDevices
      ?.getUserMedia({ audio: true, video: withCamera })
      .then((s) => {
        if (!active) {
          for (const t of s.getTracks()) t.stop()
          return
        }
        acquired = s
        setStream(s)
        setMic(s.getAudioTracks().length ? "ok" : "failed")
        if (withCamera) setCam(s.getVideoTracks().length ? "ok" : "failed")
      })
      .catch(() => {
        if (!active) return
        setMic("failed")
        if (withCamera) setCam("failed")
      })

    return () => {
      active = false
      if (acquired) for (const t of acquired.getTracks()) t.stop()
    }
  }, [withCamera, attempt])

  const retry = useCallback(() => setAttempt((n) => n + 1), [])
  return { mic, cam, stream, retry }
}

function useMicLevel(stream: MediaStream | null) {
  const barRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!stream?.getAudioTracks().length) return
    const ctx = new AudioContext()
    const analyser = ctx.createAnalyser()
    analyser.fftSize = 512
    ctx.createMediaStreamSource(stream).connect(analyser)
    const data = new Uint8Array(analyser.fftSize)
    let frame = 0
    let level = 0

    const tick = () => {
      analyser.getByteTimeDomainData(data)
      let sum = 0
      for (const v of data) sum += ((v - 128) / 128) ** 2
      const rms = Math.sqrt(sum / data.length)
      level += (Math.min(1, rms * 4) - level) * 0.3
      if (barRef.current) barRef.current.style.width = `${level * 100}%`
      frame = requestAnimationFrame(tick)
    }
    tick()

    return () => {
      cancelAnimationFrame(frame)
      void ctx.close()
    }
  }, [stream])

  return barRef
}

function StatusIcon({ status }: { status: Status }) {
  return (
    <span key={status} className="aoi-pop">
      {status === "checking" ? (
        <Loader2 className="size-4 animate-spin text-muted-foreground" />
      ) : status === "failed" ? (
        <X className="size-4 text-destructive" />
      ) : (
        <Check className="size-4" />
      )}
    </span>
  )
}

function DeviceCheck() {
  const withCamera = session.cameraRequired
  const { mic, cam, stream, retry } = useDeviceCheck(withCamera)
  const levelRef = useMicLevel(stream)
  const videoRef = useRef<HTMLVideoElement>(null)
  const [online, setOnline] = useState(navigator.onLine)

  useEffect(() => {
    if (videoRef.current) videoRef.current.srcObject = stream
  }, [stream])

  useEffect(() => {
    const update = () => setOnline(navigator.onLine)
    window.addEventListener("online", update)
    window.addEventListener("offline", update)
    return () => {
      window.removeEventListener("online", update)
      window.removeEventListener("offline", update)
    }
  }, [])

  const net: Status = online ? "ok" : "failed"
  const failed = mic === "failed" || cam === "failed"
  const ready = mic === "ok" && cam === "ok" && net === "ok"

  return (
    <Screen>
      <Title>Device check</Title>

      {withCamera && (
        <div className="aspect-video overflow-hidden rounded-lg bg-secondary">
          {cam === "ok" && (
            <video
              onLoadedData={(e) => e.currentTarget.classList.add("opacity-100")}
              ref={videoRef}
              autoPlay
              muted
              playsInline
              className="size-full -scale-x-100 object-cover opacity-0 transition-opacity duration-700"
            />
          )}
        </div>
      )}

      <div className="divide-y rounded-lg border text-sm">
        <div className="flex items-center gap-4 px-4 py-3">
          <span className="w-24 text-muted-foreground">Microphone</span>
          <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-secondary">
            <div
              ref={levelRef}
              className="h-full w-0 rounded-full bg-primary transition-[width] duration-75"
            />
          </div>
          <StatusIcon status={mic} />
        </div>
        {withCamera && (
          <div className="flex items-center justify-between gap-4 px-4 py-3">
            <span className="text-muted-foreground">Camera</span>
            <StatusIcon status={cam} />
          </div>
        )}
        <div className="flex items-center justify-between gap-4 px-4 py-3">
          <span className="text-muted-foreground">Connection</span>
          <StatusIcon status={net} />
        </div>
      </div>

      {failed ? (
        <Button size="lg" variant="outline" onClick={retry}>
          Retry
        </Button>
      ) : (
        <Button size="lg" disabled={!ready} asChild={ready}>
          {ready ? (
            <Link to="/prototype/interview">Start interview</Link>
          ) : (
            "Start interview"
          )}
        </Button>
      )}
    </Screen>
  )
}
