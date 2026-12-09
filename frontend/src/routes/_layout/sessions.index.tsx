import { useQuery } from "@tanstack/react-query"
import { createFileRoute, Link } from "@tanstack/react-router"
import { useState } from "react"

import {
  type JobPositionPublic,
  JobPositionsService,
  type SessionListItem,
  SessionsService,
} from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { requireRole } from "@/lib/auth"

export const Route = createFileRoute("/_layout/sessions/")({
  component: Sessions,
  beforeLoad: ({ context }) => requireRole(context.currentUser, "admin", "hr"),
  head: () => ({ meta: [{ title: "Interview Sessions - AOI" }] }),
})

const PAGE_SIZE = 50

const statusLabels: Record<SessionListItem["status"], string> = {
  draft: "Draft",
  open: "Open",
  in_progress: "In progress",
  completed: "Completed",
  cancelled: "Cancelled",
  expired: "Expired",
}

const evaluationLabels: Record<
  NonNullable<SessionListItem["evaluation_status"]>,
  string
> = {
  processing: "Processing",
  completed: "Completed",
  failed: "Failed",
}

const decisionLabels: Record<SessionListItem["hr_decision"], string> = {
  pending: "Pending",
  pass: "Pass",
  fail: "Fail",
}

async function loadPositions(): Promise<JobPositionPublic[]> {
  const result: JobPositionPublic[] = []
  let skip = 0
  while (true) {
    const { data } = await JobPositionsService.positionsListPositions({
      query: { skip, limit: 200 },
    })
    result.push(...data.data)
    skip += data.data.length
    if (skip >= data.count || data.data.length === 0) break
  }
  return result.sort((a, b) => a.title.localeCompare(b.title))
}

function formatTime(value: string | null | undefined) {
  return value ? new Date(value).toLocaleString() : "—"
}

function Sessions() {
  const [positionId, setPositionId] = useState("")
  const [status, setStatus] = useState<SessionListItem["status"] | "">("")
  const [page, setPage] = useState(0)
  const positions = useQuery({
    queryKey: ["job-positions", "session-options"],
    queryFn: loadPositions,
  })
  const sessions = useQuery({
    queryKey: ["sessions", "list", positionId, status, page],
    queryFn: async () =>
      (
        await SessionsService.listSessions({
          query: {
            skip: page * PAGE_SIZE,
            limit: PAGE_SIZE,
            job_position_id: positionId || undefined,
            status: status || undefined,
          },
        })
      ).data,
  })
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          Interview sessions
        </h1>
        <p className="text-muted-foreground">
          Status and progress of interview sessions
        </p>
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        <select
          aria-label="Filter by position"
          className="h-9 w-full min-w-0 rounded-md border bg-background px-3 text-sm"
          disabled={!positions.isSuccess}
          value={positionId}
          onChange={(event) => {
            setPositionId(event.target.value)
            setPage(0)
          }}
        >
          <option value="">All positions</option>
          {positions.data?.map((position) => (
            <option key={position.id} value={position.id}>
              {position.title}
              {position.status === "closed" ? " (Closed)" : ""}
            </option>
          ))}
        </select>
        <select
          aria-label="Filter by status"
          className="h-9 w-full min-w-0 rounded-md border bg-background px-3 text-sm"
          value={status}
          onChange={(event) => {
            setStatus(event.target.value as typeof status)
            setPage(0)
          }}
        >
          <option value="">All statuses</option>
          {Object.entries(statusLabels).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </div>
      {positions.isError && (
        <p role="alert" className="text-destructive">
          Unable to load positions.{" "}
          <Button variant="link" onClick={() => positions.refetch()}>
            Retry positions
          </Button>
        </p>
      )}
      {sessions.isPending && <p>Loading sessions...</p>}
      {sessions.isError && (
        <p role="alert" className="text-destructive">
          Unable to load sessions.{" "}
          <Button variant="link" onClick={() => sessions.refetch()}>
            Retry sessions
          </Button>
        </p>
      )}
      {sessions.data && (
        <>
          <div className="min-w-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Candidate</TableHead>
                  <TableHead>Position</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Progress</TableHead>
                  <TableHead>Started</TableHead>
                  <TableHead>Ends</TableHead>
                  <TableHead>Evaluation</TableHead>
                  <TableHead>Decision</TableHead>
                  <TableHead>Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {sessions.data.data.map((session) => (
                  <TableRow key={session.id} data-testid="session-row">
                    <TableCell
                      className="max-w-48 truncate font-medium"
                      title={`${session.candidate.full_name} <${session.candidate.email}>`}
                    >
                      {session.candidate.full_name}
                    </TableCell>
                    <TableCell
                      className="max-w-48 truncate"
                      title={session.job_position.title}
                    >
                      {session.job_position.title}
                    </TableCell>
                    <TableCell>
                      <Badge variant="secondary">
                        {statusLabels[session.status]}
                      </Badge>
                    </TableCell>
                    <TableCell
                      title={`${session.progress.answered_total} answers including follow-ups`}
                    >
                      {session.progress.answered_base}/
                      {session.progress.question_count}
                    </TableCell>
                    <TableCell>{formatTime(session.started_at)}</TableCell>
                    <TableCell>{formatTime(session.ends_at)}</TableCell>
                    <TableCell>
                      {session.evaluation_status
                        ? evaluationLabels[session.evaluation_status]
                        : "—"}
                    </TableCell>
                    <TableCell>{decisionLabels[session.hr_decision]}</TableCell>
                    <TableCell>
                      <Button size="sm" variant="outline" asChild>
                        <Link
                          to="/sessions/$sessionId"
                          params={{ sessionId: session.id }}
                        >
                          View
                        </Link>
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
                {sessions.data.data.length === 0 && (
                  <TableRow>
                    <TableCell colSpan={9} className="h-24 text-center">
                      No sessions found.
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
            <p>{sessions.data.count} sessions</p>
            <div className="flex items-center gap-3">
              <Button
                variant="outline"
                disabled={page === 0}
                onClick={() => setPage(page - 1)}
              >
                Previous
              </Button>
              <span>Page {page + 1}</span>
              <Button
                variant="outline"
                disabled={(page + 1) * PAGE_SIZE >= sessions.data.count}
                onClick={() => setPage(page + 1)}
              >
                Next
              </Button>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
