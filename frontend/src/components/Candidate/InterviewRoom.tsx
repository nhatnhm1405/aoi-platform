import { AxiosError } from "axios"
import { CircleCheck } from "lucide-react"
import { useCallback, useEffect, useRef, useState } from "react"

import { CandidateService, type InterviewTurnPublic } from "@/client"
import { StatusMessage, Title } from "@/components/Candidate/parts"
import { Button } from "@/components/ui/button"
import { useAnswerRecorder } from "@/hooks/useAnswerRecorder"

export function candidateError(error: unknown): string | undefined {
  return error instanceof AxiosError
    ? error.response?.data?.detail?.code
    : undefined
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
  const finish = useCallback(() => setCompleted(true), [])
  if (completed)
    return (
      <StatusMessage icon={CircleCheck} title="Interview completed">
        Your interview has ended. Thank you for your time.
      </StatusMessage>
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
  const [audioStatus, setAudioStatus] = useState("Loading question audio…")
  const [autoPlay, setAutoPlay] = useState(true)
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
        setAudioStatus("Play the audio, or read the question below.")
      })
      .catch(() => {
        if (!controller.signal.aborted)
          setAudioStatus(
            "Question audio is unavailable. Read the question below.",
          )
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
    if (mode === "text" ? !text.trim() || text.trim().length > 5000 : !mic.blob)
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
    try {
      const { data } =
        mode === "text"
          ? await CandidateService.answerText({ ...options, body: { text } })
          : await CandidateService.answerVoice({
              ...options,
              body: {
                audio: new File([mic.blob!], "answer.wav", {
                  type: "audio/wav",
                }),
              },
            })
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
          changeMode("text")
        }
        setError(
          code === "STT_EMPTY"
            ? "No speech was recognized. You can answer using text."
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
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-muted-foreground">
        <span>
          Answered: {turn.progress.answered_base} /{" "}
          {turn.progress.question_count}
        </span>
        <span role="timer" aria-label="Time remaining">
          {Math.floor(remaining / 60)}:{String(remaining % 60).padStart(2, "0")}
        </span>
      </div>
      <div className="flex min-w-0 flex-col gap-4">
        <Title>
          {turn.is_follow_up ? "Follow-up question" : "Interview question"}
        </Title>
        <p className="whitespace-pre-wrap break-words">{turn.question_text}</p>
        <p role="status" className="text-sm text-muted-foreground">
          {audioStatus}
        </p>
        {audioUrl && (
          <audio
            ref={audio}
            controls
            autoPlay={autoPlay}
            src={audioUrl}
            aria-label="Question audio"
            className="w-full min-w-0"
            onError={() =>
              setAudioStatus(
                "Question audio is unavailable. Read the question above.",
              )
            }
          >
            <track kind="captions" />
          </audio>
        )}
      </div>
      {remaining === 0 && (
        <p role="status" className="text-sm">
          Time is up. Send your current answer now.
        </p>
      )}
      <fieldset
        disabled={busy || terminal}
        className="flex min-w-0 flex-col gap-4"
      >
        <legend className="mb-3 font-medium">Your answer</legend>
        <div className="flex flex-wrap gap-2">
          <Button
            variant={mode === "voice" ? "default" : "outline"}
            aria-pressed={mode === "voice"}
            onClick={() => changeMode("voice")}
          >
            Voice answer
          </Button>
          <Button
            variant={mode === "text" ? "default" : "outline"}
            aria-pressed={mode === "text"}
            onClick={() => {
              mic.clear()
              changeMode("text")
            }}
          >
            Text answer
          </Button>
        </div>
        {mode === "text" ? (
          <>
            <label htmlFor="answer-text" className="text-sm">
              Type your answer
            </label>
            <textarea
              id="answer-text"
              value={text}
              onChange={(event) => setText(event.target.value)}
              rows={7}
              maxLength={5000}
              className="max-h-80 w-full min-w-0 resize-y rounded-md border bg-background p-3 text-sm focus-visible:outline-ring"
            />
            <span className="text-sm text-muted-foreground">
              {text.trim().length} / 5000
            </span>
          </>
        ) : (
          <>
            <p role="status" className="text-sm">
              {mic.state === "recording"
                ? "Recording… Stop when you have finished."
                : mic.state === "requesting"
                  ? "Waiting for microphone permission…"
                  : mic.state === "converting"
                    ? "Preparing your recording…"
                    : mic.blob
                      ? "Recording ready to send."
                      : "Record your answer, up to 5 minutes."}
            </p>
            {mic.error && (
              <p role="alert" className="text-sm text-destructive">
                {mic.error}
              </p>
            )}
            {mic.state === "recording" ? (
              <Button variant="outline" onClick={mic.stop}>
                Stop recording
              </Button>
            ) : (
              <Button
                variant="outline"
                disabled={recording || !!mic.blob}
                onClick={() => {
                  audio.current?.pause()
                  setAutoPlay(false)
                  void mic.record()
                }}
              >
                Record answer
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
    </>
  )
}
