import { useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { AxiosError } from "axios"
import {
  CalendarClock,
  CircleCheck,
  CircleX,
  Clock,
  LinkIcon,
  Loader2,
  PlayCircle,
  WifiOff,
} from "lucide-react"
import { useCallback, useState } from "react"

import { CandidateService, type CandidateSessionAccess } from "@/client"
import { MicrophoneCheck } from "@/components/Candidate/MicrophoneCheck"
import {
  CandidateLayout,
  InfoList,
  StatusMessage,
  Title,
} from "@/components/Candidate/parts"
import { Button } from "@/components/ui/button"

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

function Join() {
  const { token } = Route.useParams()
  const queryClient = useQueryClient()
  const checkConnection = useCallback(
    async (signal: AbortSignal) => {
      const { data } = await CandidateService.getCandidateSession({
        headers: { "X-Session-Token": token },
        signal,
      })
      if (signal.aborted) return false
      queryClient.setQueryData(["candidate-session", token], data)
      return data.access_state === "ready"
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
    <CandidateLayout>
      {query.isPending ? (
        <div
          className="flex justify-center"
          role="status"
          aria-label="Loading interview"
        >
          <Loader2 className="size-6 animate-spin text-muted-foreground" />
        </div>
      ) : query.isError ? (
        isInvalidToken(query.error) ? (
          <StatusMessage icon={LinkIcon} title="Invalid link">
            Check that you opened the full link, or contact HR for a new one.
          </StatusMessage>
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
          access={query.data}
          onRefresh={() => query.refetch()}
          checkConnection={checkConnection}
        />
      )}
    </CandidateLayout>
  )
}

function AccessScreen({
  access,
  onRefresh,
  checkConnection,
}: {
  access: CandidateSessionAccess
  onRefresh: () => void
  checkConnection: (signal: AbortSignal) => Promise<boolean>
}) {
  switch (access.access_state) {
    case "ready":
      return <Confirmation access={access} checkConnection={checkConnection} />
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
        <StatusMessage icon={PlayCircle} title="Interview in progress">
          You have already started this interview. Resuming it is not available
          yet.
        </StatusMessage>
      )
    case "completed":
      return (
        <StatusMessage icon={CircleCheck} title="Interview completed">
          Your interview has ended. Thank you for your time.
        </StatusMessage>
      )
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

function Confirmation({
  access,
  checkConnection,
}: {
  access: CandidateSessionAccess
  checkConnection: (signal: AbortSignal) => Promise<boolean>
}) {
  const [confirmed, setConfirmed] = useState(false)

  if (confirmed) {
    return <MicrophoneCheck checkConnection={checkConnection} />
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
      <Button size="lg" onClick={() => setConfirmed(true)}>
        Confirm
      </Button>
    </>
  )
}
