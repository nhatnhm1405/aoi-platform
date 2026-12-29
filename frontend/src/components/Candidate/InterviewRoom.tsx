import { AxiosError } from "axios"
import { Mic } from "lucide-react"
import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react"

import { CandidateService, type InterviewTurnPublic } from "@/client"
import { CompletedMessage } from "@/components/Candidate/CompletedScreen"
import {
  ControlRow,
  InterviewFrame,
  MicControls,
  QuestionPage,
  TypeButton,
  useMainFocus,
} from "@/components/Candidate/InterviewFrame"
import { Button } from "@/components/ui/button"
import { useAnswerRecorder } from "@/hooks/useAnswerRecorder"
import type { IconShape } from "@/lib/livingIcon"

export function candidateError(error: unknown): string | undefined {
  return error instanceof AxiosError
    ? error.response?.data?.detail?.code
    : undefined
}

const MAX_ANSWER_LENGTH = 5000

/** Seconds left, anchored to server time: the candidate's clock may be wrong. */
function useRemaining(turn: InterviewTurnPublic) {
  const [remaining, setRemaining] = useState(turn.remaining_seconds)
  useEffect(() => {
    const start = performance.now()
    const initial = Math.max(
      0,
      (Date.parse(turn.ends_at) - Date.parse(turn.server_time)) / 1000,
    )
    const update = () =>
      setRemaining(
        Math.max(0, Math.ceil(initial - (performance.now() - start) / 1000)),
      )
    update()
    const timer = setInterval(update, 1000)
    return () => clearInterval(timer)
  }, [turn])
  return remaining
}

export function InterviewRoom({
  token,
  initialTurn,
  initialMode,
}: {
  token: string
  initialTurn: InterviewTurnPublic
  initialMode: "voice" | "text"
}) {
  const [turn, setTurn] = useState(initialTurn)
  const [completed, setCompleted] = useState(false)
  const [mode, setMode] = useState(initialMode)
  const [phase, setPhase] = useState<IconShape>("loading")
  const [shake, setShake] = useState(0)
  // The answered question, until the next one has taken its place.
  const [leaving, setLeaving] = useState<string | null>(null)
  const remaining = useRemaining(turn)
  const mic = useAnswerRecorder()
  const { clear } = mic

  const finish = useCallback(
    (answered: boolean) => {
      clear()
      setLeaving(null)
      setCompleted(true)
      if (answered)
        setTurn((current) => ({
          ...current,
          progress: {
            ...current.progress,
            answered_base: Math.min(
              current.progress.question_count,
              current.progress.answered_base + 1,
            ),
          },
        }))
    },
    [clear],
  )
  const goNext = (next: InterviewTurnPublic) => {
    clear()
    if (next.turn_id !== turn.turn_id) setLeaving(turn.question_text)
    setTurn(next)
  }
  const arrived = useCallback(() => setLeaving(null), [])
  const fail = useCallback(() => setShake((count) => count + 1), [])

  return (
    <InterviewFrame
      progress={turn.progress}
      remaining={remaining}
      shape={completed || leaving !== null ? "done" : phase}
      getLevel={mic.getLevel}
      shake={shake}
      completed={completed}
      leaving={leaving}
      onArrived={arrived}
    >
      {completed ? (
        <CompletedMessage className="aoi-rise w-full px-4 pt-9 [animation-delay:600ms] motion-reduce:animate-none" />
      ) : (
        <AnswerTurn
          key={turn.turn_id}
          token={token}
          turn={turn}
          remaining={remaining}
          mic={mic}
          active={leaving === null}
          initialMode={mode}
          onMode={setMode}
          onPhase={setPhase}
          onFail={fail}
          onNext={goNext}
          onComplete={finish}
        />
      )}
    </InterviewFrame>
  )
}

function AnswerTurn({
  token,
  turn,
  remaining,
  mic,
  active,
  initialMode,
  onMode,
  onPhase,
  onFail,
  onNext,
  onComplete,
}: {
  token: string
  turn: InterviewTurnPublic
  remaining: number
  mic: ReturnType<typeof useAnswerRecorder>
  /** False while this question is still sliding in. */
  active: boolean
  initialMode: "voice" | "text"
  onMode: (mode: "voice" | "text") => void
  onPhase: (phase: IconShape) => void
  onFail: () => void
  onNext: (turn: InterviewTurnPublic) => void
  onComplete: (answered: boolean) => void
}) {
  const [mode, setMode] = useState(initialMode)
  const [text, setText] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [terminal, setTerminal] = useState(false)
  const [audioUrl, setAudioUrl] = useState<string | null>(null)
  const [audioFailed, setAudioFailed] = useState(false)
  // Until the question has been played once, or cannot or need not be.
  const [audioWaiting, setAudioWaiting] = useState(true)
  const [audioPlaying, setAudioPlaying] = useState(false)
  const audio = useRef<HTMLAudioElement | null>(null)
  const autoPlay = useRef(true)
  const heading = useRef<HTMLHeadingElement>(null)
  const wasActive = useRef(active)
  const pending = useRef(false)
  const request = useRef<AbortController | null>(null)
  const mounted = useRef(false)
  const changeMode = (mode: "voice" | "text") => {
    setMode(mode)
    onMode(mode)
  }

  useEffect(() => {
    mounted.current = true
    return () => {
      mounted.current = false
      request.current?.abort()
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    let url: string | undefined
    void CandidateService.getQuestionAudio({
      path: { turn_id: turn.turn_id },
      headers: { "X-Session-Token": token },
      responseType: "blob",
      signal: controller.signal,
    })
      .then(({ data }) => {
        if (controller.signal.aborted) return
        url = URL.createObjectURL(data as Blob)
        setAudioUrl(url)
      })
      .catch(() => {
        if (!controller.signal.aborted) setAudioFailed(true)
      })
    return () => {
      controller.abort()
      audio.current?.pause()
      if (url) URL.revokeObjectURL(url)
    }
  }, [token, turn.turn_id])

  useEffect(() => {
    if (!audioUrl) return
    const player = audio.current
    return () => player?.pause()
  }, [audioUrl])

  useEffect(() => {
    if (!audioUrl || !active || !autoPlay.current) return
    autoPlay.current = false
    // The browser may refuse to play: the candidate can still press Replay.
    audio.current?.play().catch(() => setAudioWaiting(false))
  }, [audioUrl, active])

  useEffect(() => {
    // The next question has arrived: screen readers read it from here.
    if (active && !wasActive.current)
      heading.current?.focus({ preventScroll: true })
    wasActive.current = active
  }, [active])

  useEffect(() => {
    if (remaining > 0) return
    const controller = new AbortController()
    let checking = false
    const timer = setInterval(async () => {
      if (checking || pending.current) return
      checking = true
      try {
        const { data } = await CandidateService.getCandidateSession({
          headers: { "X-Session-Token": token },
          signal: controller.signal,
        })
        if (!controller.signal.aborted && data.access_state === "completed")
          onComplete(false)
        else if (
          !controller.signal.aborted &&
          data.access_state !== "in_progress"
        ) {
          setTerminal(true)
          mic.clear()
          setError("This interview is no longer available. Contact HR.")
        }
      } catch {
        /* The answer request still reports authoritative errors. */
      } finally {
        checking = false
      }
    }, 5000)
    return () => {
      clearInterval(timer)
      controller.abort()
    }
  }, [remaining, token, onComplete, mic.clear])

  const submit = async () => {
    if (pending.current || terminal) return
    if (
      mode === "text"
        ? !text.trim() || text.trim().length > MAX_ANSWER_LENGTH
        : !mic.blob
    )
      return
    pending.current = true
    setBusy(true)
    setError(null)
    // Audio that arrives late must not start over an answer being sent.
    autoPlay.current = false
    setAudioWaiting(false)
    audio.current?.pause()
    const controller = new AbortController()
    request.current = controller
    const options = {
      path: { turn_id: turn.turn_id },
      headers: { "X-Session-Token": token },
      signal: controller.signal,
    }
    const sendVoice = async () => {
      // The live transcript (issue #111) is the answer; the WAV is the fallback
      // when live speech to text failed or its transcript has expired.
      const live = await mic.liveResult()
      if (live) {
        try {
          return await CandidateService.answerLiveText({
            ...options,
            body: live,
          })
        } catch (cause) {
          if (candidateError(cause) !== "TRANSCRIPT_INVALID") throw cause
        }
      }
      return CandidateService.answerVoice({
        ...options,
        body: {
          audio: new File([mic.blob!], "answer.wav", { type: "audio/wav" }),
        },
      })
    }
    try {
      const { data } =
        mode === "text"
          ? await CandidateService.answerText({ ...options, body: { text } })
          : await sendVoice()
      if (!mounted.current) return
      if (data.session_state === "completed") onComplete(true)
      else if (data.next_turn) onNext(data.next_turn)
    } catch (cause) {
      if (!mounted.current || controller.signal.aborted) return
      const code = candidateError(cause)
      if (code === "SESSION_ENDED") {
        onComplete(false)
        return
      }
      if (code === "INVALID_TOKEN" || code === "SESSION_NOT_AVAILABLE") {
        setTerminal(true)
        mic.clear()
        setError("This interview is no longer available. Contact HR.")
      } else if (
        code === "TURN_ALREADY_ANSWERED" ||
        code === "TURN_NOT_CURRENT"
      ) {
        // A response may be lost after the server commits. Read state before
        // allowing another attempt; never automatically resubmit an answer.
        const { data } = await CandidateService.getCurrentTurn({
          headers: { "X-Session-Token": token },
          signal: controller.signal,
        }).catch(() => ({ data: null }))
        if (!mounted.current || controller.signal.aborted) return
        if (data) onNext(data)
        else {
          const session = await CandidateService.getCandidateSession({
            headers: { "X-Session-Token": token },
            signal: controller.signal,
          }).catch(() => null)
          if (!mounted.current || controller.signal.aborted) return
          if (session?.data.access_state === "completed") onComplete(true)
          else {
            setTerminal(true)
            setError(
              "This answer was already submitted. Check the interview link again.",
            )
          }
        }
      } else {
        onFail()
        // Other failures keep the recording, so that it can be sent again.
        if (code === "STT_EMPTY" || code === "STT_UNAVAILABLE") mic.clear()
        if (code === "STT_UNAVAILABLE") changeMode("text")
        setError(
          code === "STT_EMPTY"
            ? "No speech was recognized. Please record your answer again."
            : code === "STT_UNAVAILABLE"
              ? "Transcription is unavailable. You can answer using text."
              : "Could not send your answer. Check your connection and try again.",
        )
      }
    } finally {
      pending.current = false
      if (mounted.current) setBusy(false)
    }
  }

  const recorded = mic.state === "converting" || !!mic.blob
  const step = terminal
    ? "closed"
    : busy
      ? "sending"
      : mode === "text"
        ? "text"
        : mic.state === "recording"
          ? "recording"
          : recorded
            ? "review"
            : "ready"
  const phase: IconShape =
    step === "sending"
      ? "loading"
      : step === "recording" || step === "review"
        ? step
        : audioPlaying
          ? "speaking"
          : audioWaiting && !audioFailed && !terminal
            ? "loading"
            : "yourTurn"
  // Before the first paint, so that the icon never shows the last question's.
  useLayoutEffect(() => onPhase(phase), [phase, onPhase])
  const controls = useMainFocus(step)

  const replay = () => {
    const player = audio.current
    if (!player) return
    player.currentTime = 0
    void player.play().catch(() => {})
  }
  const record = () => {
    autoPlay.current = false
    setAudioWaiting(false)
    audio.current?.pause()
    setError(null)
    void mic.record({ token, turnId: turn.turn_id })
  }
  const type = () => {
    mic.clear()
    changeMode("text")
  }
  const typed = text.trim().length
  const note =
    remaining === 0
      ? "Time is up. Send your current answer now."
      : mic.state === "requesting"
        ? "Waiting for microphone permission…"
        : audioFailed && (step === "ready" || step === "text")
          ? "Audio unavailable"
          : null

  return (
    <QuestionPage
      question={turn.question_text}
      headingRef={heading}
      controls={
        step !== "closed" && (
          <div ref={controls} className="w-full">
            {step === "recording" ? (
              <ControlRow
                main={
                  <Button
                    data-main
                    variant="ghost"
                    className="size-18 rounded-full border-3 border-primary hover:bg-primary/10"
                    onClick={mic.stop}
                    aria-label="Stop recording"
                  >
                    <span className="size-6 rounded-md bg-primary" />
                  </Button>
                }
                right={<TypeButton onClick={type} />}
              />
            ) : step === "review" ? (
              <div className="flex gap-2">
                <Button
                  variant="ghost"
                  className="h-14 flex-1 rounded-full text-base text-primary hover:text-primary"
                  disabled={!mic.blob || remaining === 0}
                  onClick={record}
                >
                  Record again
                </Button>
                <SendButton disabled={!mic.blob} onClick={submit} />
              </div>
            ) : step === "text" ? (
              <div className="flex gap-2">
                <Button
                  variant="ghost"
                  className="size-14 rounded-full text-primary hover:text-primary"
                  aria-label="Answer by voice"
                  onClick={() => changeMode("voice")}
                >
                  <Mic className="size-6" />
                </Button>
                <SendButton disabled={!typed} onClick={submit} />
              </div>
            ) : (
              <MicControls
                disabled={step === "sending"}
                onReplay={audioUrl && !audioFailed ? replay : undefined}
                onRecord={
                  mic.state === "requesting" || remaining === 0
                    ? undefined
                    : record
                }
                onType={type}
              />
            )}
          </div>
        )
      }
    >
      {audioUrl && (
        // biome-ignore lint/a11y/useMediaCaption: the question is on the page
        <audio
          ref={audio}
          src={audioUrl}
          aria-label="Question audio"
          onPlaying={() => {
            setAudioWaiting(false)
            setAudioPlaying(true)
          }}
          onPause={() => setAudioPlaying(false)}
          onEnded={() => setAudioPlaying(false)}
          onError={() => {
            setAudioPlaying(false)
            setAudioFailed(true)
          }}
        />
      )}
      {note && (
        <p
          role="status"
          className="text-center text-[0.9375rem] font-medium text-amber-700 dark:text-amber-400"
        >
          {note}
        </p>
      )}
      {(error ?? mic.error) && (
        <p
          role="alert"
          className="max-w-xl text-center text-[0.9375rem] font-medium text-destructive"
        >
          {error ?? mic.error}
        </p>
      )}
      {step === "text" && (
        <div className="flex w-full max-w-xl flex-col gap-2">
          <textarea
            aria-label="Type your answer"
            placeholder="Type your answer"
            value={text}
            onChange={(event) => setText(event.target.value)}
            maxLength={MAX_ANSWER_LENGTH}
            className="h-42 max-h-80 w-full min-w-0 resize-y rounded-[1.25rem] border bg-background px-5 py-4 text-base leading-relaxed focus-visible:outline-2 focus-visible:-outline-offset-1 focus-visible:outline-ring focus-visible:outline-solid"
          />
          {typed >= MAX_ANSWER_LENGTH * 0.9 && (
            <span className="text-sm text-muted-foreground">
              {typed} / {MAX_ANSWER_LENGTH}
            </span>
          )}
        </div>
      )}
      {(step === "recording" || step === "review") && (
        <Transcript mic={mic} review={step === "review"} />
      )}
    </QuestionPage>
  )
}

function SendButton({
  disabled,
  onClick,
}: {
  disabled: boolean
  onClick: () => Promise<void>
}) {
  return (
    <Button
      data-main
      className="h-14 flex-[1.25] rounded-full text-base font-semibold"
      disabled={disabled}
      onClick={() => void onClick()}
    >
      Send answer
    </Button>
  )
}

/** What live speech to text has heard; the recording works without it. */
function Transcript({
  mic,
  review,
}: {
  mic: ReturnType<typeof useAnswerRecorder>
  review: boolean
}) {
  const { liveState, liveText } = mic
  const box = useRef<HTMLElement>(null)
  // biome-ignore lint/correctness/useExhaustiveDependencies: new text scrolls
  useEffect(() => {
    if (box.current) box.current.scrollTop = box.current.scrollHeight
  }, [liveText])
  const message =
    liveState === "failed"
      ? "Live transcript unavailable. You can still send your recording."
      : liveText
        ? null
        : liveState === "finishing"
          ? "Finishing the transcript…"
          : liveState === "done"
            ? "No speech was heard. Record your answer again."
            : null
  if (liveState === "off" || (!liveText && !message)) return null
  return (
    <section
      ref={box}
      aria-label="Live transcript"
      aria-live="polite"
      className={
        review
          ? "aoi-rise max-h-[40dvh] w-full max-w-xl overflow-y-auto rounded-[1.25rem] bg-primary/8 px-5.5 py-5 text-[1.0625rem] leading-relaxed motion-reduce:animate-none dark:bg-primary/12"
          : "max-h-[30dvh] w-full max-w-xl overflow-y-auto text-center text-[1.0625rem] leading-relaxed text-muted-foreground"
      }
    >
      {liveText && (
        <p className="break-words whitespace-pre-wrap">{liveText}</p>
      )}
      {message && <p className="text-muted-foreground">{message}</p>}
    </section>
  )
}
