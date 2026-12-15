import { useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute, Link } from "@tanstack/react-router"
import axios from "axios"
import { useState } from "react"

import { type SessionDetail, SessionsService } from "@/client"
import { SessionCriteria } from "@/components/Sessions/SessionCriteria"
import { SessionQuestions } from "@/components/Sessions/SessionQuestions"
import { SessionResults } from "@/components/Sessions/SessionResults"
import { SessionSettings } from "@/components/Sessions/SessionSettings"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { requireRole } from "@/lib/auth"

export const Route = createFileRoute("/_layout/sessions/$sessionId")({
  component: SessionConfiguration,
  beforeLoad: ({ context }) => requireRole(context.currentUser, "admin", "hr"),
  head: () => ({ meta: [{ title: "Interview session - AOI" }] }),
})

function SessionConfiguration() {
  const [joinUrl, setJoinUrl] = useState("")
  const [linkError, setLinkError] = useState<string[]>([])
  const [pending, setPending] = useState(false)
  const [copied, setCopied] = useState(false)
  const { currentUser } = Route.useRouteContext()
  const { sessionId } = Route.useParams()
  const cache = useQueryClient()
  const detail = useQuery({
    queryKey: ["sessions", "detail", sessionId],
    refetchInterval: (query) =>
      query.state.data?.evaluation_status === "processing" ? 3000 : false,
    queryFn: async () =>
      (await SessionsService.getSession({ path: { session_id: sessionId } }))
        .data,
  })
  function onSaved(session: SessionDetail) {
    cache.setQueryData(["sessions", "detail", sessionId], session)
    void cache.invalidateQueries({ queryKey: ["candidates"] })
  }
  async function issueLink(reissue: boolean) {
    if (
      reissue &&
      !window.confirm("The previous link will stop working. Continue?")
    )
      return
    setPending(true)
    setLinkError([])
    try {
      const request = { path: { session_id: sessionId } }
      const { data } = reissue
        ? await SessionsService.reissueLink(request)
        : await SessionsService.openSession(request)
      setJoinUrl(data.join_url)
      setCopied(false)
      onSaved(data.session)
    } catch (error) {
      const body = axios.isAxiosError(error)
        ? error.response?.data?.detail
        : undefined
      setLinkError(
        Array.isArray(body?.errors)
          ? body.errors
          : [body?.message ?? "Could not issue link."],
      )
      // The status may have changed elsewhere (opened, expired, cancelled).
      void detail.refetch()
    } finally {
      setPending(false)
    }
  }
  const canWrite = currentUser.role === "hr" && detail.data?.status === "draft"
  const completed = detail.data?.status === "completed"
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <Link
        to={completed ? "/sessions" : "/candidates"}
        className="text-sm text-muted-foreground underline"
      >
        {completed ? "Back to sessions" : "Back to candidates"}
      </Link>
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-bold tracking-tight">
          {completed ? "Interview results" : "Interview session"}
        </h1>
        {detail.data && (
          <Badge variant="secondary">
            {detail.data.status.replace(/_/g, " ")}
          </Badge>
        )}
      </div>
      {detail.isPending && <p>Loading session...</p>}
      {detail.isError && (
        <p role="alert">
          Unable to load this session. It may be unavailable.{" "}
          <Button variant="link" onClick={() => detail.refetch()}>
            Retry session
          </Button>
        </p>
      )}
      {detail.data && (
        <>
          {currentUser.role === "hr" &&
            ["draft", "open"].includes(detail.data.status) && (
              <div className="grid gap-3">
                <Button
                  className="w-fit"
                  disabled={pending}
                  onClick={() => issueLink(detail.data.status === "open")}
                >
                  {pending
                    ? "Please wait..."
                    : detail.data.status === "draft"
                      ? "Open session"
                      : "Reissue link"}
                </Button>
                {linkError.length > 0 && (
                  <div role="alert">
                    {linkError.map((message) => (
                      <p key={message}>{message}</p>
                    ))}
                  </div>
                )}
                {joinUrl && (
                  <div className="grid min-w-0 gap-2">
                    <label htmlFor="join-url">Candidate link</label>
                    <input
                      id="join-url"
                      className="w-full rounded border p-2"
                      readOnly
                      value={joinUrl}
                      onFocus={(event) => event.currentTarget.select()}
                    />
                    <Button
                      className="w-fit"
                      variant="outline"
                      onClick={async () => {
                        try {
                          await navigator.clipboard.writeText(joinUrl)
                          setCopied(true)
                        } catch {
                          setLinkError([
                            "Select the link and copy it manually.",
                          ])
                        }
                      }}
                    >
                      {copied ? "Copied" : "Copy link"}
                    </Button>
                  </div>
                )}
              </div>
            )}
          <div className="grid gap-1 [overflow-wrap:anywhere]">
            <p className="font-medium">{detail.data.candidate.full_name}</p>
            <p className="text-sm text-muted-foreground">
              {detail.data.candidate.email} · {detail.data.job_position.title}
            </p>
            {!canWrite && !completed && (
              <p className="text-sm text-muted-foreground">
                Read-only session configuration.
              </p>
            )}
          </div>
          <SessionResults
            key={sessionId}
            session={detail.data}
            isHR={currentUser.role === "hr"}
          >
            <SessionSettings
              key={`settings-${sessionId}`}
              session={detail.data}
              canWrite={canWrite}
              onSaved={onSaved}
            />
            <SessionQuestions
              key={`questions-${sessionId}`}
              session={detail.data}
              canWrite={canWrite}
              onSaved={onSaved}
            />
            <SessionCriteria
              key={`criteria-${sessionId}`}
              session={detail.data}
              canWrite={canWrite}
              onSaved={onSaved}
            />
          </SessionResults>
        </>
      )}
    </div>
  )
}
