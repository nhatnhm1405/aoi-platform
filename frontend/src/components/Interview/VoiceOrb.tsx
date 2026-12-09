import { useEffect, useRef } from "react"

import { cn } from "@/lib/utils"

export type OrbState =
  | "idle"
  | "speaking"
  | "listening"
  | "recording"
  | "thinking"

function targetLevel(state: OrbState, t: number) {
  switch (state) {
    case "speaking": {
      const wave =
        (Math.sin(t * 7) + Math.sin(t * 11.3) + Math.sin(t * 3.1)) / 3
      const syllables = Math.max(0, Math.sin(t * 2.2))
      return 0.25 + 0.75 * Math.abs(wave) * syllables
    }
    case "recording": {
      const wave = (Math.sin(t * 9.7) + Math.sin(t * 5.3)) / 2
      return 0.2 + 0.6 * Math.abs(wave) * (0.6 + 0.4 * Math.random())
    }
    case "listening":
      return 0.12 + 0.06 * Math.sin(t * 2)
    case "thinking":
      return 0.18
    default:
      return 0
  }
}

export function VoiceOrb({
  state,
  className,
}: {
  state: OrbState
  className?: string
}) {
  const coreRef = useRef<HTMLDivElement>(null)
  const glowRef = useRef<HTMLDivElement>(null)
  const stateRef = useRef(state)
  stateRef.current = state

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return
    let frame = 0
    let level = 0
    const start = performance.now()

    const tick = (now: number) => {
      const t = (now - start) / 1000
      const target = targetLevel(stateRef.current, t)
      level += (target - level) * 0.15

      if (coreRef.current) {
        coreRef.current.style.transform = `scale(${1 + level * 0.12})`
      }
      if (glowRef.current) {
        glowRef.current.style.transform = `scale(${1 + level * 0.45})`
        glowRef.current.style.opacity = String(level * 0.9)
      }
      frame = requestAnimationFrame(tick)
    }

    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [])

  const blue =
    state === "speaking" || state === "recording" || state === "thinking"

  return (
    <div
      className={cn(
        "aoi-pop relative grid size-48 place-items-center [--aoi-ease:cubic-bezier(0.22,1,0.36,1)] motion-reduce:animate-none",
        className,
      )}
      aria-hidden
    >
      <div
        ref={glowRef}
        style={{ opacity: 0 }}
        className="absolute inset-4 rounded-full bg-primary/40 blur-2xl"
      />
      <div
        ref={coreRef}
        className="relative size-full overflow-hidden rounded-full ring-1 ring-border"
      >
        {/* Neutral and blue layers crossfade, since gradients cannot transition */}
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_35%_30%,#FFFFFF,#F1F1F1_55%,#E2E2E2)] shadow-[inset_0_-12px_32px_rgba(0,0,0,0.06)] dark:bg-[radial-gradient(circle_at_35%_30%,#525252,#262626_55%,#171717)]" />
        <div
          className={cn(
            "absolute inset-0 bg-[radial-gradient(circle_at_35%_30%,#93C5FD,#2563EB_55%,#1E40AF)] shadow-[inset_0_-12px_32px_rgba(30,64,175,0.45)] transition-opacity duration-700 ease-out motion-reduce:transition-none",
            blue ? "opacity-100" : "opacity-0",
          )}
        />
        <div
          className={cn(
            "absolute inset-0 animate-spin rounded-full bg-[conic-gradient(from_0deg,transparent_0deg,rgba(255,255,255,0.45)_60deg,transparent_120deg)] transition-opacity duration-500 [animation-duration:1.6s] motion-reduce:animate-none motion-reduce:transition-none",
            state === "thinking" ? "opacity-100" : "opacity-0",
          )}
        />
      </div>
    </div>
  )
}
