import { createFileRoute, Link, useNavigate } from "@tanstack/react-router"
import { Mic, RotateCcw, Square } from "lucide-react"
import { type ReactNode, useEffect, useState } from "react"

import { mockTranscript, questions, session } from "@/components/Prototype/mock"
import { TimingTable } from "@/components/Prototype/TimingTable"
import {
  type LivePhase,
  useLiveInterview,
} from "@/components/Prototype/useLiveInterview"
import { type OrbState, VoiceOrb } from "@/components/Prototype/VoiceOrb"
import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"

export const Route = createFileRoute("/prototype/interview")({
  component: Interview,
})

type Phase = "speaking" | "listening" | "recording" | "review" | "thinking"
type Mode = "voice" | "text"
type Source = "mock" | "live"

const orbFor: Record<Phase, OrbState> = {
  speaking: "speaking",
  listening: "listening",
  recording: "recording",
  review: "listening",
  thinking: "thinking",
}

function formatTime(total: number) {
  const m = Math.floor(total / 60)
  const s = total % 60
  return `${m}:${String(s).padStart(2, "0")}`
}

function useSeconds(running: boolean, resetKey: unknown) {
  const [seconds, setSeconds] = useState(0)
  // biome-ignore lint/correctness/useExhaustiveDependencies: reset on key change
  useEffect(() => setSeconds(0), [resetKey])
  useEffect(() => {
    if (!running) return
    const id = setInterval(() => setSeconds((s) => s + 1), 1000)
    return () => clearInterval(id)
  }, [running])
  return seconds
}

function Interview() {
  // "mock" keeps the offline prototype; "live" uses the microphone and the
  // real AI through the development-only /dev/ai endpoints (issue #51).
  const [source, setSource] = useState<Source>("mock")
  const switcher = <SourceSwitch source={source} onChange={setSource} />
  return source === "mock" ? (
    <MockInterview switcher={switcher} />
  ) : (
    <LiveInterview switcher={switcher} />
  )
}

function SourceSwitch({
  source,
  onChange,
}: {
  source: Source
  onChange: (source: Source) => void
}) {
  return (
    <div className="flex items-center gap-2">
      <SourceToggle source={source} onChange={onChange} />
      {/* Live transcript next to Gemini STT (issue #85), development only. */}
      <Link
        to="/prototype/live-stt"
        className="rounded-full bg-secondary px-3 py-1 text-xs text-muted-foreground transition-colors hover:text-foreground"
      >
        Live STT
      </Link>
    </div>
  )
}

function SourceToggle({
  source,
  onChange,
}: {
  source: Source
  onChange: (source: Source) => void
}) {
  return (
    <div className="relative grid grid-cols-2 rounded-full bg-secondary p-0.5 text-xs">
      <span
        className={cn(
          "absolute inset-y-0.5 left-0.5 w-[calc(50%-2px)] rounded-full bg-background shadow-sm transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)]",
          source === "live" && "translate-x-full",
        )}
      />
      {(["mock", "live"] as const).map((s) => (
        <button
          key={s}
          type="button"
          onClick={() => onChange(s)}
          className={cn(
            "relative rounded-full px-3 py-0.5 capitalize transition-colors duration-300",
            source === s ? "font-medium" : "text-muted-foreground",
          )}
        >
          {s}
        </button>
      ))}
    </div>
  )
}

function MockInterview({ switcher }: { switcher: ReactNode }) {
  const navigate = useNavigate()
  const [index, setIndex] = useState(0)
  const [phase, setPhase] = useState<Phase>("speaking")
  const [mode, setMode] = useState<Mode>("voice")
  const [text, setText] = useState("")

  const elapsed = useSeconds(true, "session")
  const answerTime = useSeconds(phase === "recording", phase === "recording")
  const remaining = Math.max(0, session.durationMin * 60 - elapsed)

  // AI reads the question, then waits for the answer
  useEffect(() => {
    if (phase !== "speaking") return
    const id = setTimeout(() => setPhase("listening"), 2800)
    return () => clearTimeout(id)
  }, [phase])

  // AI processes the answer, then moves on
  useEffect(() => {
    if (phase !== "thinking") return
    const id = setTimeout(() => {
      if (index + 1 >= questions.length) {
        void navigate({ to: "/prototype/complete" })
        return
      }
      setIndex((i) => i + 1)
      setText("")
      setPhase("speaking")
    }, 1600)
    return () => clearTimeout(id)
  }, [phase, index, navigate])

  const busy = phase === "speaking" || phase === "thinking"
  const progress =
    ((index + (phase === "thinking" ? 1 : 0)) / questions.length) * 100

  return (
    <div className="flex flex-1 flex-col">
      <div className="h-0.5 bg-secondary">
        <div
          className="h-full bg-primary transition-[width] duration-500"
          style={{ width: `${progress}%` }}
        />
      </div>

      <div className="flex items-center justify-between px-6 py-4 text-sm tabular-nums text-muted-foreground">
        <span>
          <span key={index} className="aoi-rise inline-block">
            {index + 1}
          </span>{" "}
          / {questions.length}
        </span>
        {switcher}
        <span>{formatTime(remaining)}</span>
      </div>

      <div className="flex flex-1 flex-col items-center justify-center gap-10 px-4 sm:px-6">
        <VoiceOrb state={orbFor[phase]} className="size-40 sm:size-48" />
        <p
          key={index}
          className="aoi-rise max-w-xl text-center text-xl font-medium leading-snug tracking-tight [animation-delay:150ms] sm:text-2xl"
        >
          {questions[index]}
        </p>
      </div>

      <div className="mx-auto flex w-full max-w-xl flex-col items-center gap-6 px-4 pt-6 pb-10 sm:px-6">
        {mode === "voice" ? (
          <VoiceControls
            phase={phase}
            busy={busy}
            answerTime={answerTime}
            onRecord={() => setPhase("recording")}
            onStop={() => setPhase("review")}
            onRetry={() => setPhase("listening")}
            onSubmit={() => setPhase("thinking")}
          />
        ) : (
          <div key="text" className="aoi-rise flex w-full flex-col gap-3">
            <textarea
              value={text}
              onChange={(e) => setText(e.target.value)}
              disabled={busy}
              rows={4}
              placeholder="Your answer"
              className="w-full resize-none rounded-lg border bg-background px-4 py-3 text-sm outline-none placeholder:text-muted-foreground focus-visible:ring-[3px] focus-visible:ring-ring/30 disabled:opacity-50"
            />
            <Button
              size="lg"
              disabled={busy || !text.trim()}
              onClick={() => setPhase("thinking")}
            >
              Submit
            </Button>
          </div>
        )}

        <div className="relative grid grid-cols-2 rounded-full bg-secondary p-1 text-xs">
          <span
            className={cn(
              "absolute inset-y-1 left-1 w-[calc(50%-4px)] rounded-full bg-background shadow-sm transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)]",
              mode === "text" && "translate-x-full",
            )}
          />
          {(["voice", "text"] as const).map((m) => (
            <button
              key={m}
              type="button"
              disabled={phase === "recording"}
              onClick={() => {
                setMode(m)
                if (phase === "review") setPhase("listening")
              }}
              className={cn(
                "relative rounded-full px-3 py-1 capitalize transition-colors duration-300 disabled:opacity-50",
                mode === m ? "font-medium" : "text-muted-foreground",
              )}
            >
              {m}
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}

function VoiceControls({
  phase,
  busy,
  answerTime,
  reviewText = mockTranscript,
  onRecord,
  onStop,
  onRetry,
  onSubmit,
}: {
  phase: Phase
  busy: boolean
  answerTime: number
  reviewText?: string
  onRecord: () => void
  onStop: () => void
  onRetry: () => void
  onSubmit: () => void
}) {
  if (phase === "review") {
    return (
      <div className="aoi-stagger flex w-full flex-col gap-3">
        <p className="rounded-lg bg-secondary px-4 py-3 text-sm leading-relaxed">
          {reviewText}
        </p>
        <div className="grid grid-cols-2 gap-2">
          <Button size="lg" variant="outline" onClick={onRetry}>
            <RotateCcw />
            Re-record
          </Button>
          <Button size="lg" onClick={onSubmit}>
            Submit
          </Button>
        </div>
      </div>
    )
  }

  const recording = phase === "recording"

  return (
    <div className="aoi-rise flex flex-col items-center gap-3">
      <span
        className={cn(
          "h-5 text-sm tabular-nums text-muted-foreground transition-all duration-300",
          recording ? "opacity-100" : "translate-y-1 opacity-0",
        )}
      >
        {formatTime(answerTime)}
      </span>
      <button
        type="button"
        disabled={busy}
        onClick={recording ? onStop : onRecord}
        aria-label={recording ? "Stop" : "Answer"}
        className={cn(
          "relative grid size-16 place-items-center rounded-full transition-all duration-300 hover:scale-105 active:scale-95 disabled:scale-100 disabled:opacity-40",
          recording
            ? "bg-foreground text-background"
            : "bg-primary text-primary-foreground hover:bg-primary/90",
        )}
      >
        {recording && (
          <span className="absolute inset-0 animate-ping rounded-full bg-foreground/20" />
        )}
        <span key={String(recording)} className="aoi-pop">
          {recording ? (
            <Square className="size-5 fill-current" />
          ) : (
            <Mic className="size-6" />
          )}
        </span>
      </button>
    </div>
  )
}

const liveOrb: Record<LivePhase, OrbState> = {
  idle: "listening",
  speaking: "speaking",
  listening: "listening",
  recording: "recording",
  review: "listening",
  thinking: "thinking",
  done: "listening",
}

function LiveInterview({ switcher }: { switcher: ReactNode }) {
  const live = useLiveInterview()
  const { phase } = live
  const answerTime = useSeconds(phase === "recording", phase === "recording")
  const progress = phase === "done" ? 100 : (live.baseIndex / live.total) * 100

  return (
    <div className="flex flex-1 flex-col items-center">
      <div className="h-0.5 w-full bg-secondary">
        <div
          className="h-full bg-primary transition-[width] duration-500"
          style={{ width: `${progress}%` }}
        />
      </div>

      <div className="flex w-full items-center justify-between px-6 py-4 text-sm tabular-nums text-muted-foreground">
        <span>
          {Math.min(live.baseIndex + 1, live.total)} / {live.total}
        </span>
        {switcher}
        <span>Live · Gemini</span>
      </div>

      <div className="flex flex-1 flex-col items-center justify-center gap-10 px-4 py-6 sm:px-6">
        <VoiceOrb state={liveOrb[phase]} className="size-40 sm:size-48" />
        <p
          key={live.question}
          className="aoi-rise max-w-xl text-center text-xl font-medium leading-snug tracking-tight sm:text-2xl"
        >
          {phase === "idle"
            ? "Live mode uses your microphone and the real AI through the local backend."
            : phase === "done"
              ? "Interview complete."
              : live.question}
        </p>
      </div>

      <div className="mx-auto flex w-full max-w-xl flex-col items-center gap-4 px-4 pt-2 pb-8 sm:px-6">
        {phase === "idle" && (
          <Button size="lg" onClick={live.start}>
            Start live interview
          </Button>
        )}
        {phase !== "idle" && phase !== "done" && (
          <VoiceControls
            phase={phase}
            busy={phase === "speaking" || phase === "thinking"}
            answerTime={answerTime}
            reviewText={
              live.sampleText ??
              `Answer recorded (${formatTime(live.recordedSeconds)}). Submit to transcribe it.`
            }
            onRecord={() => void live.record()}
            onStop={live.stop}
            onRetry={live.retry}
            onSubmit={() => void live.submit()}
          />
        )}
        {phase === "listening" && (
          <Button
            size="sm"
            variant="ghost"
            onClick={() => void live.prepareSample()}
          >
            Use sample answer
          </Button>
        )}
        {live.message && (
          <p className="text-center text-sm text-destructive">{live.message}</p>
        )}
      </div>

      <TimingTable rows={live.rows} />
    </div>
  )
}
