import { useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { AxiosError } from "axios"
import {
  CalendarClock,
  CircleX,
  Clock,
  LinkIcon,
  Loader2,
  PlayCircle,
  WifiOff,
} from "lucide-react"
import { useCallback, useEffect, useRef, useState } from "react"

import {
  CandidateService,
  type CandidateSessionAccess,
  type InterviewTurnPublic,
} from "@/client"
import { CompletedScreen } from "@/components/Candidate/CompletedScreen"
import {
  candidateError,
  InterviewRoom,
} from "@/components/Candidate/InterviewRoom"
import { MicrophoneCheck } from "@/components/Candidate/MicrophoneCheck"
import {
  CandidateLayout,
  InfoList,
  StatusMessage,
  Title,
} from "@/components/Candidate/parts"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"

export const Route = createFileRoute("/join/$token")({
  component: Join,
  head: () => ({
    meta: [
      { title: "Interview - AOI" },
      // The token is part of this page's URL; never send it to other sites.
      { name: "referrer", content: "no-referrer" },
    ],
  }),
})

function isInvalidToken(error: unknown) {
  return (
    error instanceof AxiosError &&
    error.response?.status === 401 &&
    error.response.data?.detail?.code === "INVALID_TOKEN"
  )
}

function formatTime(value: string | null | undefined) {
  return value
    ? new Date(value).toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      })
    : null
}

function InvalidLink() {
  return (
    <StatusMessage icon={LinkIcon} title="Invalid link">
      Check that you opened the full link, or contact HR for a new one.
    </StatusMessage>
  )
}

function Join() {
  const { token } = Route.useParams()
  return <JoinSession key={token} token={token} />
}

function JoinSession({ token }: { token: string }) {
  const queryClient = useQueryClient()
  const [interview, setInterview] = useState<{
    turn: InterviewTurnPublic
    mode: "voice" | "text"
  } | null>(null)
  const checkConnection = useCallback(
    async (signal: AbortSignal) => {
      const { data } = await CandidateService.getCandidateSession({
        headers: { "X-Session-Token": token },
        signal,
      })
      signal.throwIfAborted()
      queryClient.setQueryData(["candidate-session", token], data)
      return data
    },
    [queryClient, token],
  )
  const query = useQuery({
    queryKey: ["candidate-session", token],
    queryFn: async () =>
      (
        await CandidateService.getCandidateSession({
          headers: { "X-Session-Token": token },
        })
      ).data,
    retry: (count, error) => !isInvalidToken(error) && count < 2,
    refetchOnWindowFocus: false,
    gcTime: 0,
  })

  return (
    <CandidateLayout wide={!!interview}>
      {interview ? (
        <InterviewRoom
          token={token}
          initialTurn={interview.turn}
          initialMode={interview.mode}
        />
      ) : query.isPending ? (
        <div
          className="flex justify-center"
          role="status"
          aria-label="Loading interview"
        >
          <Loader2 className="size-6 animate-spin text-muted-foreground" />
        </div>
      ) : query.isError ? (
        isInvalidToken(query.error) ? (
          <InvalidLink />
        ) : (
          <StatusMessage
            icon={WifiOff}
            title="Cannot load the interview"
            action={
              <Button
                variant="outline"
                onClick={() => query.refetch()}
                disabled={query.isFetching}
              >
                Try again
              </Button>
            }
          >
            Check your connection and try again.
          </StatusMessage>
        )
      ) : (
        <AccessScreen
          key={token}
          token={token}
          access={query.data}
          onRefresh={() => query.refetch()}
          checkConnection={checkConnection}
          onStart={(turn, mode) => setInterview({ turn, mode })}
        />
      )}
    </CandidateLayout>
  )
}

function AccessScreen({
  token,
  access,
  onRefresh,
  checkConnection,
  onStart,
}: {
  token: string
  access: CandidateSessionAccess
  onRefresh: () => void
  checkConnection: (signal: AbortSignal) => Promise<CandidateSessionAccess>
  onStart: (turn: InterviewTurnPublic, mode: "voice" | "text") => void
}) {
  const [resumeMode, setResumeMode] = useState<"voice" | "text" | null>(null)
  switch (
    access.access_state === "ready" && resumeMode
      ? "in_progress"
      : access.access_state
  ) {
    case "ready":
      return (
        <Confirmation
          token={token}
          access={access}
          checkConnection={checkConnection}
          onStart={onStart}
          onResume={setResumeMode}
        />
      )
    case "not_yet_open": {
      const until = formatTime(access.available_until)
      return (
        <StatusMessage
          icon={CalendarClock}
          title="Not open yet"
          action={
            <Button variant="outline" onClick={onRefresh}>
              Check again
            </Button>
          }
        >
          <p>You can join from {formatTime(access.available_from)}.</p>
          {until && <p>The link closes at {until}.</p>}
        </StatusMessage>
      )
    }
    case "in_progress":
      return (
        <ResumeInterview
          token={token}
          checkConnection={checkConnection}
          onContinue={(turn) => onStart(turn, resumeMode ?? "voice")}
        />
      )
    case "completed":
      return <CompletedScreen />
    case "expired":
      return (
        <StatusMessage icon={Clock} title="Link expired">
          The time to join this interview has passed. Contact HR if you still
          need to take it.
        </StatusMessage>
      )
    case "cancelled":
      return (
        <StatusMessage icon={CircleX} title="Interview cancelled">
          This interview has been cancelled. Contact HR for details.
        </StatusMessage>
      )
  }
}

function ResumeInterview({
  token,
  checkConnection,
  onContinue,
}: {
  token: string
  checkConnection: (signal: AbortSignal) => Promise<CandidateSessionAccess>
  onContinue: (turn: InterviewTurnPublic) => void
}) {
  const query = useQuery({
    queryKey: ["resume-interview", token],
    queryFn: async ({ signal }) => {
      try {
        const { data } = await CandidateService.getCurrentTurn({
          headers: { "X-Session-Token": token },
          signal,
        })
        return { turn: data, receivedAt: performance.now() }
      } catch (error) {
        if (candidateError(error) === "SESSION_ENDED")
          return "completed" as const
        if (candidateError(error) !== "SESSION_NOT_AVAILABLE") throw error
        // An answer submitted during grace can leave no open turn.
        const access = await checkConnection(signal)
        return access.access_state
      }
    },
    retry: false,
    refetchOnWindowFocus: false,
    gcTime: 0,
  })

  if (query.isPending)
    return (
      <Loader2
        role="status"
        aria-label="Loading interview"
        className="mx-auto size-6 animate-spin"
      />
    )
  if (query.isError) {
    if (isInvalidToken(query.error)) return <InvalidLink />
    return (
      <StatusMessage
        icon={WifiOff}
        title="Cannot load the current question"
        action={<Button onClick={() => query.refetch()}>Try again</Button>}
      >
        Check your connection and try again.
      </StatusMessage>
    )
  }
  if (query.data === "completed") return <CompletedScreen />
  // checkConnection updates the parent access screen for other terminal states.
  if (typeof query.data === "string" || query.data.turn.remaining_seconds <= 0)
    return <Finalizing token={token} checkConnection={checkConnection} />

  return (
    <ResumePrompt
      {...query.data}
      onContinue={onContinue}
      finalizing={
        <Finalizing token={token} checkConnection={checkConnection} />
      }
    />
  )
}

function Finalizing({
  token,
  checkConnection,
}: {
  token: string
  checkConnection: (signal: AbortSignal) => Promise<CandidateSessionAccess>
}) {
  const poll = useQuery({
    queryKey: ["finalizing-interview", token],
    queryFn: ({ signal }) => checkConnection(signal),
    initialData: null,
    staleTime: 5000,
    refetchInterval: 5000,
    refetchOnWindowFocus: false,
    retry: false,
    gcTime: 0,
  })
  if (isInvalidToken(poll.error)) return <InvalidLink />
  return (
    <StatusMessage
      icon={Clock}
      title="Time is up, your interview is being finalized"
    >
      We'll check again automatically.
    </StatusMessage>
  )
}

function ResumePrompt({
  turn,
  receivedAt,
  onContinue,
  finalizing,
}: {
  finalizing: React.ReactNode
  turn: InterviewTurnPublic
  receivedAt: number
  onContinue: (turn: InterviewTurnPublic) => void
}) {
  const offset = Date.parse(turn.server_time) - receivedAt
  const deadline = Date.parse(turn.ends_at) - offset
  const secondsLeft = useCallback(
    () => Math.max(0, Math.ceil((deadline - performance.now()) / 1000)),
    [deadline],
  )
  const [remaining, setRemaining] = useState(turn.remaining_seconds)
  useEffect(() => {
    const timer = setInterval(() => setRemaining(secondsLeft()), 1000)
    return () => clearInterval(timer)
  }, [secondsLeft])
  if (!remaining) return finalizing
  const resume = () => {
    // Time spent on this screen counts towards the original deadline.
    const now = performance.now() + offset
    const seconds = secondsLeft()
    if (!seconds) return setRemaining(0)
    onContinue({
      ...turn,
      server_time: new Date(now).toISOString(),
      remaining_seconds: seconds,
    })
  }
  return (
    <>
      <Title>Interview in progress</Title>
      <InfoList
        rows={[
          {
            label: "Questions answered",
            value: `${turn.progress.answered_base} / ${turn.progress.question_count}`,
          },
          {
            label: "Time remaining",
            value: (
              <span role="timer" className="tabular-nums">
                {Math.floor(remaining / 60)}:
                {String(remaining % 60).padStart(2, "0")}
              </span>
            ),
          },
        ]}
      />
      <Button size="lg" onClick={resume}>
        <PlayCircle />
        Continue interview
      </Button>
    </>
  )
}

function Confirmation({
  onResume,
  token,
  access,
  checkConnection,
  onStart,
}: {
  onResume: (mode: "voice" | "text") => void
  token: string
  access: CandidateSessionAccess
  checkConnection: (signal: AbortSignal) => Promise<CandidateSessionAccess>
  onStart: (turn: InterviewTurnPublic, mode: "voice" | "text") => void
}) {
  const [confirmed, setConfirmed] = useState(false)
  const [starting, setStarting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const startPending = useRef(false)

  const startInterview = async (answerMode: "voice" | "text") => {
    if (startPending.current) return
    startPending.current = true
    setStarting(true)
    setError(null)
    try {
      const { data } = await CandidateService.startInterview({
        headers: { "X-Session-Token": token },
      })
      onStart(data, answerMode)
    } catch (cause) {
      if (candidateError(cause) === "SESSION_ALREADY_STARTED") {
        onResume(answerMode)
      } else
        setError(
          candidateError(cause) === "SESSION_NOT_READY"
            ? "The interview configuration is not ready. Contact HR."
            : "Cannot start the interview. Check your connection or contact HR.",
        )
    } finally {
      startPending.current = false
      setStarting(false)
    }
  }

  if (confirmed) {
    return (
      <>
        <MicrophoneCheck
          requireCamera={access.require_camera === true}
          checkConnection={checkConnection}
          onStart={(mode) => void startInterview(mode)}
          starting={starting}
        />
        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
      </>
    )
  }
  return (
    <>
      <Title>Confirm your details</Title>
      <InfoList
        rows={[
          { label: "Name", value: access.candidate?.full_name },
          { label: "Email", value: access.candidate?.email },
          { label: "Position", value: access.job_position?.title },
        ]}
      />
      <div className="flex flex-col gap-2">
        <Button size="lg" onClick={() => setConfirmed(true)}>
          Confirm
        </Button>
        <Dialog>
          <DialogTrigger asChild>
            <Button size="lg" variant="ghost" className="text-muted-foreground">
              Something is wrong
            </Button>
          </DialogTrigger>
          <DialogContent className="sm:max-w-sm">
            <DialogHeader>
              <DialogTitle>Contact HR</DialogTitle>
              <DialogDescription>
                Please contact HR to correct your details before starting the
                interview.
              </DialogDescription>
            </DialogHeader>
            <DialogFooter>
              <DialogClose asChild>
                <Button variant="outline" aria-label="Close guidance">
                  Close
                </Button>
              </DialogClose>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>
    </>
  )
}
