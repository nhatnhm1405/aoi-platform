import { useEffect, useRef, useState } from "react"

import { Button } from "@/components/ui/button"
import type { useCameraCheck } from "@/hooks/useCameraCheck"

export function CameraCheck({
  camera,
  enable,
}: Pick<ReturnType<typeof useCameraCheck>, "camera" | "enable">) {
  const video = useRef<HTMLVideoElement | null>(null)
  const [permission, setPermission] = useState<PermissionState | null>(null)

  useEffect(() => {
    let active = true
    let status: PermissionStatus | undefined
    const update = () => setPermission(status?.state ?? null)
    // Permission queries are optional. Only a live stream passes the check.
    navigator.permissions
      ?.query({ name: "camera" as PermissionName })
      .then((result) => {
        if (!active) return
        status = result
        update()
        status.addEventListener("change", update)
      })
      .catch(() => {})
    return () => {
      active = false
      status?.removeEventListener("change", update)
    }
  }, [])

  useEffect(() => {
    const element = video.current
    if (!element || camera.state !== "ready") return
    element.srcObject = camera.stream
    return () => {
      element.srcObject = null
    }
  }, [camera])

  return (
    <section
      aria-label="Camera"
      className="flex flex-col gap-3 rounded-lg border p-4"
    >
      <h2 className="font-medium">Camera</h2>
      <p className="text-sm text-muted-foreground">
        Check your camera before starting in voice or text mode. Video is not
        recorded or sent.
      </p>
      {camera.state === "ready" ? (
        <>
          <video
            ref={video}
            aria-label="Camera preview"
            autoPlay
            muted
            playsInline
            className="aspect-video max-h-48 w-full rounded-md bg-black object-cover sm:max-h-64"
          />
          <p role="status" className="text-sm">
            Camera ready
          </p>
        </>
      ) : (
        <>
          {permission && (
            <p className="text-sm">
              Camera permission:{" "}
              {
                {
                  granted: "Allowed",
                  denied: "Blocked",
                  prompt: "Not granted yet",
                }[permission]
              }
            </p>
          )}
          {camera.state === "error" && (
            <p role="alert" className="text-sm text-destructive">
              {camera.error}
            </p>
          )}
          <Button
            variant="outline"
            disabled={camera.state === "requesting"}
            onClick={() => void enable()}
          >
            {camera.state === "requesting"
              ? "Waiting for camera permission…"
              : camera.state === "error"
                ? "Retry camera"
                : "Enable camera"}
          </Button>
        </>
      )}
    </section>
  )
}
