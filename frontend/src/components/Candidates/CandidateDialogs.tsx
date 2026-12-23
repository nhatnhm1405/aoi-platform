import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { useState } from "react"

import {
  type CandidatePublic,
  CandidatesService,
  type JobPositionPublic,
} from "@/client"
import { CandidateCV } from "@/components/Candidates/CandidateCV"
import { CreateSession } from "@/components/Sessions/CreateSession"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { handleError } from "@/utils"

export const statusLabels: Record<CandidatePublic["status"], string> = {
  new: "New",
  interviewing: "Interviewing",
  awaiting_decision: "Awaiting decision",
  passed: "Passed",
  failed: "Failed",
}

export function CandidateForm({
  candidate,
  positions,
  onClose,
  onSaved,
}: {
  candidate: CandidatePublic | null
  positions: JobPositionPublic[]
  onClose: () => void
  onSaved: () => void
}) {
  const cache = useQueryClient()
  const [error, setError] = useState("")
  const [form, setForm] = useState({
    full_name: candidate?.full_name ?? "",
    email: candidate?.email ?? "",
    phone: candidate?.phone ?? "",
    job_position_id: candidate?.job_position_id ?? "",
  })
  const detail = useQuery({
    queryKey: ["candidates", "detail", candidate?.id],
    queryFn: async () =>
      (
        await CandidatesService.getCandidate({
          path: { candidate_id: candidate!.id },
        })
      ).data,
    enabled: candidate !== null,
  })
  const hasSessions = !!detail.data?.sessions.length
  const mutation = useMutation({
    mutationFn: () => {
      const body = {
        ...form,
        full_name: form.full_name.trim(),
        email: form.email.trim(),
        phone: form.phone.trim() || null,
      }
      return candidate
        ? CandidatesService.updateCandidate({
            path: { candidate_id: candidate.id },
            body,
          })
        : CandidatesService.createCandidate({ body })
    },
    onError: handleError.bind(setError),
    onSuccess: async () => {
      await cache.invalidateQueries({ queryKey: ["candidates"] })
      onSaved()
      onClose()
    },
  })
  const canSave =
    !mutation.isPending &&
    !!form.full_name.trim() &&
    !!form.email.trim() &&
    !!form.job_position_id &&
    (!candidate || detail.isSuccess)

  return (
    <Dialog
      open
      onOpenChange={(open) => !open && !mutation.isPending && onClose()}
    >
      <DialogContent className="max-h-[85dvh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>
            {candidate ? "Edit candidate" : "Add candidate"}
          </DialogTitle>
          <DialogDescription>
            Each profile belongs to one position. For another application,
            create a new profile.
          </DialogDescription>
        </DialogHeader>
        <form
          className="grid gap-4"
          onSubmit={(event) => {
            event.preventDefault()
            if (canSave) {
              setError("")
              mutation.mutate()
            }
          }}
        >
          <label htmlFor="candidate-name" className="grid gap-2">
            Full name
            <Input
              id="candidate-name"
              required
              maxLength={200}
              value={form.full_name}
              onChange={(event) =>
                setForm({ ...form, full_name: event.target.value })
              }
            />
          </label>
          <label htmlFor="candidate-email" className="grid gap-2">
            Email
            <Input
              id="candidate-email"
              type="email"
              required
              maxLength={320}
              value={form.email}
              onChange={(event) =>
                setForm({ ...form, email: event.target.value })
              }
            />
          </label>
          <label htmlFor="candidate-phone" className="grid gap-2">
            Phone
            <Input
              id="candidate-phone"
              type="tel"
              maxLength={30}
              value={form.phone}
              onChange={(event) =>
                setForm({ ...form, phone: event.target.value })
              }
            />
          </label>
          <label htmlFor="candidate-position" className="grid gap-2">
            Position
            <select
              id="candidate-position"
              aria-label="Position"
              className="h-9 w-full min-w-0 rounded-md border bg-background px-3 text-sm"
              required
              disabled={hasSessions || (!!candidate && !detail.isSuccess)}
              value={form.job_position_id}
              onChange={(event) =>
                setForm({ ...form, job_position_id: event.target.value })
              }
            >
              <option value="">Select a position</option>
              {positions
                .filter(
                  (position) =>
                    position.status === "open" ||
                    position.id === candidate?.job_position_id,
                )
                .map((position) => (
                  <option key={position.id} value={position.id}>
                    {position.title}
                    {position.status === "closed" ? " (Closed)" : ""}
                  </option>
                ))}
            </select>
          </label>
          {hasSessions && (
            <p className="text-sm text-muted-foreground">
              Position cannot change after an interview session exists.
            </p>
          )}
          {!candidate &&
            !positions.some((position) => position.status === "open") && (
              <p>No open positions. Create or reopen a position first.</p>
            )}
          {detail.isError && (
            <p role="alert" className="text-destructive">
              Unable to load candidate details.{" "}
              <Button
                type="button"
                variant="link"
                onClick={() => detail.refetch()}
              >
                Retry
              </Button>
            </p>
          )}
          {error && (
            <p role="alert" className="text-destructive">
              {error}
            </p>
          )}
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              disabled={mutation.isPending}
              onClick={onClose}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={!canSave}>
              {mutation.isPending ? "Saving..." : "Save"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function CandidateDetails({
  candidate,
  onClose,
  canWrite = false,
}: {
  candidate: CandidatePublic
  onClose: () => void
  canWrite?: boolean
}) {
  const [creating, setCreating] = useState(false)
  const detail = useQuery({
    queryKey: ["candidates", "detail", candidate.id],
    queryFn: async () =>
      (
        await CandidatesService.getCandidate({
          path: { candidate_id: candidate.id },
        })
      ).data,
  })
  if (creating) {
    return (
      <CreateSession
        candidateId={candidate.id}
        candidateName={candidate.full_name}
        onClose={() => setCreating(false)}
        onCreated={onClose}
      />
    )
  }
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[85dvh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Candidate details</DialogTitle>
          <DialogDescription>
            Profile and interview session history.
          </DialogDescription>
        </DialogHeader>
        {detail.isPending && <p>Loading candidate...</p>}
        {detail.isError && (
          <p role="alert">
            Unable to load candidate.{" "}
            <Button variant="link" onClick={() => detail.refetch()}>
              Retry
            </Button>
          </p>
        )}
        {detail.data && (
          <>
            <dl className="grid gap-3 text-sm">
              {[
                ["Full name", detail.data.full_name],
                ["Email", detail.data.email],
                ["Phone", detail.data.phone || "Not provided"],
                ["Position", detail.data.job_position_title],
                ["Status", statusLabels[detail.data.status]],
              ].map(([label, value]) => (
                <div key={label}>
                  <dt className="text-muted-foreground">{label}</dt>
                  <dd className="break-words font-medium">{value}</dd>
                </div>
              ))}
            </dl>
            <CandidateCV
              key={candidate.id}
              candidateId={candidate.id}
              hasCV={detail.data.has_cv}
              canWrite={canWrite}
            />
            <h2 className="font-semibold">Interview sessions</h2>
            {detail.data.sessions.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No interview sessions yet.
              </p>
            ) : (
              <ul className="grid gap-3">
                {detail.data.sessions.map((session) => (
                  <li
                    key={session.id}
                    className="rounded-md border p-3 text-sm"
                  >
                    <p>Session: {session.status.replace(/_/g, " ")}</p>
                    <Link
                      to="/sessions/$sessionId"
                      params={{ sessionId: session.id }}
                      className="inline-block py-2 underline"
                    >
                      View configuration
                    </Link>
                    <p>Decision: {session.hr_decision}</p>
                    <p>
                      Created: {new Date(session.created_at).toLocaleString()}
                    </p>
                    {session.completed_at && (
                      <p>
                        Completed:{" "}
                        {new Date(session.completed_at).toLocaleString()}
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
        <DialogFooter>
          {canWrite && (
            <Button
              disabled={!detail.isSuccess}
              onClick={() => setCreating(true)}
            >
              Create session
            </Button>
          )}
          <Button variant="outline" onClick={onClose}>
            Done
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

export function DeleteCandidate({
  candidate,
  onClose,
  onDeleted,
}: {
  candidate: CandidatePublic
  onClose: () => void
  onDeleted: () => void
}) {
  const cache = useQueryClient()
  const [error, setError] = useState("")
  const mutation = useMutation({
    mutationFn: () =>
      CandidatesService.deleteCandidate({
        path: { candidate_id: candidate.id },
      }),
    onError: handleError.bind(setError),
    onSuccess: async () => {
      await cache.invalidateQueries({ queryKey: ["candidates"] })
      onDeleted()
      onClose()
    },
  })
  return (
    <Dialog
      open
      onOpenChange={(open) => !open && !mutation.isPending && onClose()}
    >
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Delete candidate</DialogTitle>
          <DialogDescription>
            Delete the profile for {candidate.full_name} ({candidate.email})?
            Candidates with an open or in-progress interview cannot be deleted.
          </DialogDescription>
        </DialogHeader>
        {error && (
          <p role="alert" className="text-destructive">
            {error}
          </p>
        )}
        <DialogFooter>
          <Button
            variant="outline"
            disabled={mutation.isPending}
            onClick={onClose}
          >
            Cancel
          </Button>
          <Button
            variant="destructive"
            disabled={mutation.isPending}
            onClick={() => mutation.mutate()}
          >
            {mutation.isPending ? "Deleting..." : "Delete"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
