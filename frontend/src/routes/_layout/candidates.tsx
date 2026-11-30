import { useQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { useState } from "react"

import {
  type CandidatePublic,
  CandidatesService,
  type JobPositionPublic,
  JobPositionsService,
} from "@/client"
import {
  CandidateDetails,
  CandidateForm,
  DeleteCandidate,
  statusLabels,
} from "@/components/Candidates/CandidateDialogs"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { requireRole } from "@/lib/auth"

export const Route = createFileRoute("/_layout/candidates")({
  component: Candidates,
  beforeLoad: ({ context }) => requireRole(context.currentUser, "admin", "hr"),
  head: () => ({ meta: [{ title: "Candidates - AOI" }] }),
})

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

function Candidates() {
  const { currentUser } = Route.useRouteContext()
  const canWrite = currentUser.role === "hr"
  const [search, setSearch] = useState("")
  const [positionId, setPositionId] = useState("")
  const [status, setStatus] = useState<CandidatePublic["status"] | "">("")
  const [page, setPage] = useState(0)
  const [form, setForm] = useState<{
    candidate: CandidatePublic | null
  } | null>(null)
  const [viewing, setViewing] = useState<CandidatePublic | null>(null)
  const [deleting, setDeleting] = useState<CandidatePublic | null>(null)
  const positions = useQuery({
    queryKey: ["job-positions", "candidate-options"],
    queryFn: loadPositions,
  })
  const candidates = useQuery({
    queryKey: ["candidates", "list", search, positionId, status, page],
    queryFn: async () =>
      (
        await CandidatesService.listCandidates({
          query: {
            skip: page * 50,
            limit: 50,
            q: search || undefined,
            job_position_id: positionId || undefined,
            status: status || undefined,
          },
        })
      ).data,
  })
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Candidates</h1>
          <p className="text-muted-foreground">
            Manage candidate profiles by position
          </p>
        </div>
        {canWrite && (
          <Button
            disabled={!positions.isSuccess}
            onClick={() => setForm({ candidate: null })}
          >
            Add candidate
          </Button>
        )}
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        <Input
          aria-label="Search candidates"
          placeholder="Search by name or email"
          maxLength={320}
          value={search}
          onChange={(event) => {
            setSearch(event.target.value)
            setPage(0)
          }}
        />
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
      {candidates.isPending && <p>Loading candidates...</p>}
      {candidates.isError && (
        <p role="alert" className="text-destructive">
          Unable to load candidates.{" "}
          <Button variant="link" onClick={() => candidates.refetch()}>
            Retry candidates
          </Button>
        </p>
      )}
      {candidates.data && (
        <>
          <div className="min-w-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Full name</TableHead>
                  <TableHead>Email</TableHead>
                  <TableHead>Phone</TableHead>
                  <TableHead>Position</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {candidates.data.data.map((candidate) => (
                  <TableRow key={candidate.id}>
                    <TableCell
                      className="max-w-48 truncate font-medium"
                      title={candidate.full_name}
                    >
                      {candidate.full_name}
                    </TableCell>
                    <TableCell
                      className="max-w-56 truncate"
                      title={candidate.email}
                    >
                      {candidate.email}
                    </TableCell>
                    <TableCell>{candidate.phone || "—"}</TableCell>
                    <TableCell
                      className="max-w-48 truncate"
                      title={candidate.job_position_title}
                    >
                      {candidate.job_position_title}
                    </TableCell>
                    <TableCell>
                      <Badge variant="secondary">
                        {statusLabels[candidate.status]}
                      </Badge>
                    </TableCell>
                    <TableCell>
                      <div className="flex gap-2">
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => setViewing(candidate)}
                        >
                          View
                        </Button>
                        {canWrite && (
                          <>
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={!positions.isSuccess}
                              onClick={() => setForm({ candidate })}
                            >
                              Edit
                            </Button>
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => setDeleting(candidate)}
                            >
                              Delete
                            </Button>
                          </>
                        )}
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
                {candidates.data.data.length === 0 && (
                  <TableRow>
                    <TableCell colSpan={6} className="h-24 text-center">
                      No candidates found.
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
            <p>{candidates.data.count} candidates</p>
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
                disabled={(page + 1) * 50 >= candidates.data.count}
                onClick={() => setPage(page + 1)}
              >
                Next
              </Button>
            </div>
          </div>
        </>
      )}
      {form && positions.data && (
        <CandidateForm
          candidate={form.candidate}
          positions={positions.data}
          onClose={() => setForm(null)}
          onSaved={() => setPage(0)}
        />
      )}
      {viewing && (
        <CandidateDetails
          candidate={viewing}
          canWrite={canWrite}
          onClose={() => setViewing(null)}
        />
      )}
      {deleting && (
        <DeleteCandidate
          candidate={deleting}
          onClose={() => setDeleting(null)}
          onDeleted={() => setPage(0)}
        />
      )}
    </div>
  )
}
