import { Clock, Keyboard, Mic, RotateCcw } from "lucide-react"
import {
  type ReactNode,
  type Ref,
  useEffect,
  useLayoutEffect,
  useRef,
} from "react"

import type { InterviewTurnPublic } from "@/client"
import { Logo } from "@/components/Common/Logo"
import { LivingIcon } from "@/components/Interview/LivingIcon"
import { Button } from "@/components/ui/button"
import { DONE_MS, type IconShape } from "@/lib/livingIcon"
import { cn } from "@/lib/utils"

const spoken: Record<IconShape, string> = {
  loading: "Loading",
  speaking: "Playing the question",
  yourTurn: "Your turn to answer",
  recording: "Recording",
  review: "Recording stopped. Check your answer.",
  done: "Answer sent",
}

/** Next question: the circle lifts, the pages slide under it, it lands. */
const LIFT_MS = 200
const SLIDE_MS = 450
const NEXT_MS = 900
const HOLD_MS = 90

export function InterviewFrame({
  progress,
  remaining,
  shape,
  getLevel,
  shake,
  completed,
  leaving,
  onArrived,
  children,
}: {
  progress: InterviewTurnPublic["progress"]
  remaining: number
  shape: IconShape
  getLevel: () => number
  shake: number
  completed: boolean
  /** The answered question while it slides away for the next one. */
  leaving: string | null
  onArrived: () => void
  children: ReactNode
}) {
  const icon = useRef<HTMLDivElement>(null)
  const shadow = useRef<HTMLDivElement>(null)
  const pages = useRef<HTMLDivElement>(null)
  const isLeaving = leaving !== null

  // A layout effect, so that ending the animation and moving the new page into
  // place happen in the same paint.
  useLayoutEffect(() => {
    if (!isLeaving) return
    const reduced = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches
    window.scrollTo({ top: 0, behavior: reduced ? "auto" : "smooth" })
    if (reduced) {
      const timer = setTimeout(onArrived, 650)
      return () => clearTimeout(timer)
    }
    const animations: Animation[] = []
    const play = (
      element: HTMLElement | null,
      frames: Keyframe[],
      options: KeyframeAnimationOptions,
    ) => {
      if (element)
        animations.push(element.animate(frames, { fill: "both", ...options }))
    }
    const start = setTimeout(() => {
      const lifted = LIFT_MS / NEXT_MS
      const landing = (LIFT_MS + SLIDE_MS) / NEXT_MS
      const hit = landing + 0.13
      const rise = "cubic-bezier(.2,.9,.3,1)"
      const fall = "cubic-bezier(.5,0,.8,.5)"
      play(
        icon.current,
        [
          { transform: "scale(1)", easing: rise },
          { offset: lifted, transform: "scale(1.12)" },
          { offset: landing, transform: "scale(1.12)", easing: fall },
          {
            offset: hit,
            transform: "scale(.96)",
            easing: "cubic-bezier(.2,.8,.3,1)",
          },
          { transform: "scale(1)" },
        ],
        { duration: NEXT_MS },
      )
      play(
        shadow.current,
        [
          { opacity: 0, easing: rise },
          { offset: lifted, opacity: 1 },
          { offset: landing, opacity: 1, easing: fall },
          { offset: hit, opacity: 0 },
          { opacity: 0 },
        ],
        { duration: NEXT_MS },
      )
      play(
        pages.current,
        [{ transform: "translateX(0)" }, { transform: "translateX(-100%)" }],
        {
          delay: LIFT_MS,
          duration: SLIDE_MS,
          easing: "cubic-bezier(.65,0,.35,1)",
        },
      )
    }, DONE_MS + HOLD_MS)
    const end = setTimeout(onArrived, DONE_MS + HOLD_MS + NEXT_MS)
    return () => {
      clearTimeout(start)
      clearTimeout(end)
      for (const animation of animations) animation.cancel()
    }
  }, [isLeaving, onArrived])

  return (
    <section
      className="flex flex-1 flex-col overflow-x-clip"
      aria-label="Interview room"
    >
      <header className="px-4 pt-4 sm:px-8">
        <div className="flex h-9 items-center justify-between">
          <Logo className="h-7" asLink={false} />
          {!completed && <Timer remaining={remaining} />}
        </div>
        <Progress
          answered={progress.answered_base}
          total={progress.question_count}
        />
      </header>
      <div
        ref={icon}
        className="relative z-10 mx-auto mt-[clamp(1.5rem,10dvh,5.5rem)] size-30 shrink-0"
      >
        <div
          ref={shadow}
          aria-hidden="true"
          className="absolute inset-3 rounded-full opacity-0 shadow-[0_26px_40px_-10px_rgba(3,60,50,.42),0_8px_16px_-6px_rgba(3,60,50,.2)] dark:shadow-[0_26px_40px_-8px_#000]"
        />
        <LivingIcon
          shape={shape}
          getLevel={getLevel}
          shake={shake}
          className="relative"
        />
      </div>
      <p
        role="status"
        data-testid="interview-phase"
        data-state={shape}
        className="sr-only"
      >
        {completed ? "Interview completed" : spoken[shape]}
      </p>
      <div ref={pages} className="relative flex flex-1 flex-col">
        {isLeaving && (
          <div aria-hidden="true" inert className="absolute inset-0 flex">
            <QuestionPage
              question={leaving}
              controls={<MicControls disabled />}
            />
          </div>
        )}
        <div
          inert={isLeaving}
          className={cn("flex flex-1", isLeaving && "relative left-full")}
        >
          {children}
        </div>
      </div>
    </section>
  )
}

function Timer({ remaining }: { remaining: number }) {
  return (
    <div
      className={cn(
        "flex h-9 items-center gap-1.5 rounded-full border pr-3.5 pl-3 text-sm font-medium tabular-nums transition-colors duration-300",
        remaining <= 60
          ? "border-amber-700 text-amber-700 dark:border-amber-400 dark:text-amber-400"
          : "text-muted-foreground",
      )}
    >
      <Clock className="size-4" aria-hidden="true" />
      <span role="timer" aria-label="Time remaining">
        {Math.floor(remaining / 60)}:{String(remaining % 60).padStart(2, "0")}
      </span>
    </div>
  )
}

/** One segment per main question; a follow-up stays on its question's. */
function Progress({ answered, total }: { answered: number; total: number }) {
  return (
    <div
      role="progressbar"
      aria-label="Interview progress"
      aria-valuemin={0}
      aria-valuemax={total}
      aria-valuenow={answered}
      aria-valuetext={`${answered} of ${total} questions answered`}
      className="mt-3.5 flex gap-1.5"
    >
      {Array.from({ length: total }, (_, index) => (
        <div
          key={index}
          className={cn(
            "h-1 flex-1 overflow-hidden rounded-full transition-colors duration-300",
            index === answered ? "bg-primary/35" : "bg-primary/12",
          )}
        >
          <div
            className={cn(
              "h-full origin-left rounded-full bg-primary transition-transform duration-500 ease-out motion-reduce:transition-none",
              index < answered ? "scale-x-100" : "scale-x-0",
            )}
          />
        </div>
      ))}
    </div>
  )
}

export function QuestionPage({
  question,
  children,
  controls,
  headingRef,
}: {
  question: string
  children?: ReactNode
  controls?: ReactNode
  headingRef?: Ref<HTMLHeadingElement>
}) {
  return (
    <div className="flex w-full min-w-0 flex-col items-center gap-6 px-4 pt-9 pb-4 sm:px-8 sm:pb-8">
      {/* Follow-ups look the same on purpose: candidates need not know. */}
      <h1
        ref={headingRef}
        tabIndex={-1}
        className={cn(
          "w-full max-w-3xl text-center leading-tight font-medium tracking-tight text-balance break-words whitespace-pre-wrap outline-none",
          question.length > 160
            ? "text-xl sm:text-[1.75rem]"
            : "text-[1.75rem] sm:text-[2.5rem]",
        )}
      >
        {question}
      </h1>
      {children}
      {controls && (
        <div className="sticky bottom-4 mt-auto flex h-26 w-full max-w-110 shrink-0 items-center justify-center rounded-[2rem] border bg-background px-4 shadow-[0_10px_30px_-18px_rgba(3,60,50,.22)] sm:bottom-8">
          {controls}
        </div>
      )}
    </div>
  )
}

const sideButton =
  "h-12 rounded-full px-3.5 text-[0.9375rem] text-muted-foreground"

/** The round main button always stays in the middle of the three. */
export function ControlRow({
  left,
  main,
  right,
}: {
  left?: ReactNode
  main: ReactNode
  right?: ReactNode
}) {
  return (
    <div className="grid w-full grid-cols-[1fr_4.5rem_1fr] items-center justify-items-center">
      <div>{left}</div>
      {main}
      <div>{right}</div>
    </div>
  )
}

export function TypeButton({
  disabled,
  onClick,
}: {
  disabled?: boolean
  onClick?: () => void
}) {
  return (
    <Button
      variant="ghost"
      className={sideButton}
      disabled={disabled}
      onClick={onClick}
    >
      <Keyboard className="size-5" />
      Type
    </Button>
  )
}

export function MicControls({
  disabled = false,
  onReplay,
  onRecord,
  onType,
}: {
  disabled?: boolean
  /** Without a handler the button is shown but disabled. */
  onReplay?: () => void
  onRecord?: () => void
  onType?: () => void
}) {
  return (
    <ControlRow
      left={
        <Button
          variant="ghost"
          className={sideButton}
          disabled={disabled || !onReplay}
          onClick={onReplay}
        >
          <RotateCcw className="size-4.5" />
          Replay
        </Button>
      }
      main={
        <Button
          data-main
          className="size-18 rounded-full transition-transform active:scale-92 motion-reduce:transition-none"
          aria-label="Record answer"
          disabled={disabled || !onRecord}
          onClick={onRecord}
        >
          <Mic className="size-7.5" />
        </Button>
      }
      right={<TypeButton disabled={disabled || !onType} onClick={onType} />}
    />
  )
}

/** Keeps keyboard focus when a step replaces the button that was pressed. */
export function useMainFocus(step: string) {
  const area = useRef<HTMLDivElement>(null)
  const previous = useRef(step)
  useEffect(() => {
    if (previous.current === step) return
    previous.current = step
    if (document.activeElement && document.activeElement !== document.body)
      return
    area.current
      ?.querySelector<HTMLElement>("[data-main]:not(:disabled)")
      ?.focus({ preventScroll: true })
  }, [step])
  return area
}
