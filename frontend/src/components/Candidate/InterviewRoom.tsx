import { AxiosError } from "axios"
import { Mic, Square } from "lucide-react"
import { useCallback, useEffect, useRef, useState } from "react"

import { CandidateService, type InterviewTurnPublic } from "@/client"
import { CompletedScreen } from "@/components/Candidate/CompletedScreen"
import { InterviewFrame } from "@/components/Candidate/InterviewFrame"
import { Button } from "@/components/ui/button"
import { useAnswerRecorder } from "@/hooks/useAnswerRecorder"

export function candidateError(error: unknown): string | undefined {
  return error instanceof AxiosError
    ? error.response?.data?.detail?.code
    : undefined
}

const liveLabels = {
  connecting: "Connecting live transcript…",
  listening: "Live transcript",
  finishing: "Finishing the transcript…",
  done: "What we heard",
  failed: "Live transcript unavailable. You can still send your recording.",
} as const

const MAX_ANSWER_LENGTH = 5000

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
  const finish = useCallback(() => setCompleted(true), [])
  if (completed)
    return (
      <div className="flex flex-1 items-center justify-center px-4 pb-24 sm:px-6">
        <CompletedScreen />
      </div>
    )
  return (
    <AnswerTurn
      key={turn.turn_id}
      token={token}
      turn={turn}
      initialMode={mode}
      onMode={setMode}
      onNext={setTurn}
      onComplete={finish}
    />
  )
}

function AnswerTurn({
  token,
  turn,
  initialMode,
  onMode,
  onNext,
  onComplete,
}: {
  token: string
  turn: InterviewTurnPublic
  initialMode: "voice" | "text"
  onMode: (mode: "voice" | "text") => void
  onNext: (turn: InterviewTurnPublic) => void
  onComplete: () => void
}) {
  const [mode, setMode] = useState(initialMode)
  const [text, setText] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [terminal, setTerminal] = useState(false)
  const [audioUrl, setAudioUrl] = useState<string | null>(null)
  const [audioFailed, setAudioFailed] = useState(false)
  const [autoPlay, setAutoPlay] = useState(true)
  const [audioPlaying, setAudioPlaying] = useState(false)
  const [remaining, setRemaining] = useState(turn.remaining_seconds)
  const audio = useRef<HTMLAudioElement | null>(null)
  const pending = useRef(false)
  const request = useRef<AbortController | null>(null)
  const mounted = useRef(false)
  const mic = useAnswerRecorder()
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
    // Anchor to server time rather than the candidate's potentially wrong clock.
    const start = performance.now()
    const initial = Math.max(
      0,
      (Date.parse(turn.ends_at) - Date.parse(turn.server_time)) / 1000,
    )
    const timer = setInterval(
      () =>
        setRemaining(
          Math.max(0, Math.ceil(initial - (performance.now() - start) / 1000)),
        ),
      1000,
    )
    return () => clearInterval(timer)
  }, [turn])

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
          onComplete()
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
      mic.clear()
      if (data.session_state === "completed") onComplete()
      else if (data.next_turn) onNext(data.next_turn)
    } catch (cause) {
      if (!mounted.current || controller.signal.aborted) return
      const code = candidateError(cause)
      if (code === "SESSION_ENDED") {
        onComplete()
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
          if (session?.data.access_state === "completed") onComplete()
          else {
            setTerminal(true)
            setError(
              "This answer was already submitted. Check the interview link again.",
            )
          }
        }
      } else {
        if (mode === "voice") {
          mic.clear()
          if (code !== "STT_EMPTY") changeMode("text")
        }
        setError(
          code === "STT_EMPTY"
            ? "No speech was recognized. Please record your answer again."
            : code === "STT_UNAVAILABLE"
              ? "Transcription is unavailable. You can answer using text."
              : "Could not send your answer. Your typed answer is kept; check your connection and try again.",
        )
      }
    } finally {
      pending.current = false
      if (mounted.current) setBusy(false)
    }
  }

  const recording =
    mic.state === "recording" ||
    mic.state === "requesting" ||
    mic.state === "converting"
  const sendOnly = remaining === 0 && !!mic.blob
  const phase =
    busy || mic.state === "converting"
      ? "thinking"
      : mic.state === "recording"
        ? "recording"
        : audioPlaying
          ? "speaking"
          : mic.state === "requesting" || terminal
            ? "idle"
            : "listening"
  return (
    <InterviewFrame
      turn={turn}
      remaining={remaining}
      phase={phase}
      audio={
        <>
          {audioFailed && (
            <p role="status" className="text-sm text-muted-foreground">
              Audio unavailable
            </p>
          )}
          {audioUrl && (
            <audio
              ref={audio}
              controls
              autoPlay={autoPlay}
              src={audioUrl}
              aria-label="Question audio"
              className="w-full min-w-0"
              onPlaying={() => setAudioPlaying(true)}
              onPause={() => setAudioPlaying(false)}
              onEnded={() => setAudioPlaying(false)}
              onError={() => {
                setAudioPlaying(false)
                setAudioFailed(true)
              }}
            >
              <track kind="captions" />
            </audio>
          )}
        </>
      }
    >
      {remaining === 0 && (
        <p role="status" className="text-sm">
          Time is up. Send your current answer now.
        </p>
      )}
      <fieldset
        disabled={busy || terminal}
        className="flex min-w-0 flex-col gap-4"
      >
        <legend className="sr-only">Your answer</legend>
        {/* biome-ignore lint/a11y/useSemanticElements: a nested fieldset would repeat the legend */}
        <div
          role="group"
          aria-label="Answer mode"
          className="grid grid-cols-2 gap-1 rounded-full bg-secondary p-1"
        >
          <Button
            variant="ghost"
            className={`rounded-full ${mode === "voice" ? "bg-background shadow-sm" : "text-muted-foreground"}`}
            disabled={sendOnly}
            aria-pressed={mode === "voice"}
            onClick={() => changeMode("voice")}
          >
            Voice
          </Button>
          <Button
            variant="ghost"
            className={`rounded-full ${mode === "text" ? "bg-background shadow-sm" : "text-muted-foreground"}`}
            disabled={sendOnly}
            aria-pressed={mode === "text"}
            onClick={() => {
              mic.clear()
              changeMode("text")
            }}
          >
            Text
          </Button>
        </div>
        {mode === "text" ? (
          <>
            <textarea
              aria-label="Type your answer"
              placeholder="Type your answer"
              value={text}
              onChange={(event) => setText(event.target.value)}
              rows={4}
              maxLength={MAX_ANSWER_LENGTH}
              className="max-h-80 w-full min-w-0 resize-y rounded-md border bg-background p-3 text-sm focus-visible:outline-ring"
            />
            {text.trim().length >= MAX_ANSWER_LENGTH * 0.9 && (
              <span className="text-sm text-muted-foreground">
                {text.trim().length} / {MAX_ANSWER_LENGTH}
              </span>
            )}
          </>
        ) : (
          <>
            {/* While recording and converting, the line under the orb says it. */}
            <p
              role="status"
              className="text-center text-sm text-muted-foreground empty:hidden"
            >
              {mic.state === "requesting"
                ? "Waiting for microphone permission…"
                : recording
                  ? null
                  : mic.blob
                    ? "Ready to send"
                    : "Up to 5 minutes"}
            </p>
            {mic.error && (
              <p role="alert" className="text-sm text-destructive">
                {mic.error}
              </p>
            )}
            {mic.liveState !== "off" && (
              <section
                aria-label="Live transcript"
                aria-live="polite"
                className="min-w-0 rounded-md border bg-secondary/40 p-3 text-sm"
              >
                <p className="text-xs text-muted-foreground">
                  {liveLabels[mic.liveState]}
                </p>
                {mic.liveText ? (
                  <p className="mt-1 whitespace-pre-wrap break-words">
                    {mic.liveText}
                  </p>
                ) : (
                  mic.liveState === "done" && (
                    <p className="mt-1">
                      No speech was heard. Record your answer again.
                    </p>
                  )
                )}
              </section>
            )}
            {mic.state === "recording" ? (
              <Button
                className="size-16 self-center rounded-full bg-foreground text-background hover:bg-foreground/90"
                onClick={mic.stop}
                aria-label="Stop recording"
              >
                <Square className="size-5 fill-current" />
              </Button>
            ) : (
              <Button
                className="size-16 self-center rounded-full"
                aria-label={mic.blob ? "Re-record answer" : "Record answer"}
                disabled={recording || remaining === 0}
                onClick={() => {
                  audio.current?.pause()
                  setAutoPlay(false)
                  setError(null)
                  void mic.record({ token, turnId: turn.turn_id })
                }}
              >
                <Mic className="size-6" />
              </Button>
            )}
          </>
        )}
        <Button
          onClick={() => void submit()}
          disabled={recording || (mode === "text" ? !text.trim() : !mic.blob)}
        >
          {busy ? "Sending answer…" : "Send answer"}
        </Button>
      </fieldset>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
    </InterviewFrame>
  )
}
