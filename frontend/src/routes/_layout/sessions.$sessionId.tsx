import { useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute, Link } from "@tanstack/react-router"

import { type SessionDetail, SessionsService } from "@/client"
import { SessionCriteria } from "@/components/Sessions/SessionCriteria"
import { SessionQuestions } from "@/components/Sessions/SessionQuestions"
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
  const { currentUser } = Route.useRouteContext()
  const { sessionId } = Route.useParams()
  const cache = useQueryClient()
  const detail = useQuery({
    queryKey: ["sessions", "detail", sessionId],
    queryFn: async () =>
      (await SessionsService.getSession({ path: { session_id: sessionId } }))
        .data,
  })
  function onSaved(session: SessionDetail) {
    cache.setQueryData(["sessions", "detail", sessionId], session)
    void cache.invalidateQueries({ queryKey: ["candidates"] })
  }
  const canWrite = currentUser.role === "hr" && detail.data?.status === "draft"
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <Link
        to="/candidates"
        className="text-sm text-muted-foreground underline"
      >
        Back to candidates
      </Link>
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-bold tracking-tight">Interview session</h1>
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
          <div className="grid gap-1 [overflow-wrap:anywhere]">
            <p className="font-medium">{detail.data.candidate.full_name}</p>
            <p className="text-sm text-muted-foreground">
              {detail.data.candidate.email} · {detail.data.job_position.title}
            </p>
            {!canWrite && (
              <p className="text-sm text-muted-foreground">
                Read-only session configuration.
              </p>
            )}
          </div>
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
        </>
      )}
    </div>
  )
}
