import type { ReactNode } from "react"

import type { InterviewTurnPublic } from "@/client"
import { type OrbState, VoiceOrb } from "@/components/Interview/VoiceOrb"

const phaseLabels: Record<OrbState, string> = {
  idle: "Getting ready",
  speaking: "Playing question",
  listening: "Ready for your answer",
  recording: "Recording your answer",
  thinking: "Processing your answer",
}

export function InterviewFrame({
  turn,
  remaining,
  phase,
  audio,
  children,
}: {
  turn: InterviewTurnPublic
  remaining: number
  phase: OrbState
  audio: ReactNode
  children: ReactNode
}) {
  const total = turn.progress.question_count
  const answered = turn.progress.answered_base
  return (
    <section className="flex flex-1 flex-col" aria-label="Interview room">
      <div
        role="progressbar"
        aria-label="Interview progress"
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={answered}
        aria-valuetext={`${answered} of ${total} base questions answered`}
        className="h-0.5 bg-secondary"
      >
        <div
          className="h-full bg-primary transition-[width] duration-500 motion-reduce:transition-none"
          style={{
            width: `${total ? Math.min(100, (answered / total) * 100) : 0}%`,
          }}
        />
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-4 text-sm tabular-nums text-muted-foreground sm:px-6">
        <span>
          Answered: {answered} / {total}
        </span>
        <span role="timer" aria-label="Time remaining">
          {Math.floor(remaining / 60)}:{String(remaining % 60).padStart(2, "0")}
        </span>
      </div>
      <div className="flex flex-1 flex-col items-center justify-center gap-6 px-4 pt-6 sm:px-6">
        <VoiceOrb state={phase} className="size-32 sm:size-40" />
        <p
          role="status"
          data-testid="interview-phase"
          data-state={phase}
          className="text-sm text-muted-foreground"
        >
          {phaseLabels[phase]}
        </p>
        <div className="flex w-full max-w-xl min-w-0 flex-col gap-4 text-center">
          <h1 className="text-sm text-muted-foreground">
            {turn.is_follow_up ? "Follow-up question" : "Interview question"}
          </h1>
          <p className="whitespace-pre-wrap break-words text-xl font-medium leading-snug tracking-tight sm:text-2xl">
            {turn.question_text}
          </p>
          {audio}
        </div>
      </div>
      <div className="mx-auto flex w-full max-w-xl min-w-0 flex-col gap-4 px-4 pt-8 pb-10 sm:px-6">
        {children}
      </div>
    </section>
  )
}
