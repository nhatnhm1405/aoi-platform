import { useCallback, useEffect, useRef, useState } from "react"

type CameraState =
  | { state: "idle" | "requesting" }
  | { state: "error"; error: string }
  | { state: "ready"; stream: MediaStream }

function cameraError(error: unknown) {
  if (error instanceof DOMException) {
    switch (error.name) {
      case "NotAllowedError":
      case "SecurityError":
        return "Camera access is blocked. Allow it in your browser settings and try again."
      case "NotFoundError":
        return "No camera was found. Connect one and try again."
      case "NotReadableError":
        return "The camera is busy or unavailable. Close other apps using it and try again."
    }
  }
  return "Could not start the camera. Check the device and try again."
}

export function useCameraCheck(required: boolean) {
  const [camera, setCamera] = useState<CameraState>({ state: "idle" })
  const stream = useRef<MediaStream | null>(null)
  const generation = useRef(0)

  const release = useCallback(() => {
    generation.current++
    for (const track of stream.current?.getTracks() ?? []) {
      track.onended = null
      track.stop()
    }
    stream.current = null
  }, [])

  useEffect(() => {
    if (!required) setCamera({ state: "idle" })
    return release
  }, [required, release])

  function isLive() {
    return stream.current?.getVideoTracks()[0]?.readyState === "live"
  }

  async function enable() {
    if (!required) return
    release()
    const id = generation.current
    if (!navigator.mediaDevices?.getUserMedia) {
      setCamera({
        state: "error",
        error:
          "Camera access is unavailable. Use a supported browser on HTTPS or localhost.",
      })
      return
    }
    setCamera({ state: "requesting" })
    try {
      const acquired = await navigator.mediaDevices.getUserMedia({
        video: true,
        audio: false,
      })
      if (generation.current !== id) {
        for (const track of acquired.getTracks()) track.stop()
        return
      }
      stream.current = acquired
      const track = acquired.getVideoTracks()[0]
      if (track?.readyState !== "live") throw new Error("No live camera")
      track.onended = () => {
        if (generation.current !== id) return
        release()
        setCamera({
          state: "error",
          error: "Camera disconnected. Reconnect it and try again.",
        })
      }
      setCamera({ state: "ready", stream: acquired })
    } catch (error) {
      if (generation.current !== id) return
      release()
      setCamera({ state: "error", error: cameraError(error) })
    }
  }

  return { camera, enable, isLive }
}
