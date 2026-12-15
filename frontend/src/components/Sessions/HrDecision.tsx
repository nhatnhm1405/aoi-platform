import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"
import {
  type DecisionInput,
  type SessionDetail,
  SessionsService,
} from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"

export type ResultProps = { session: SessionDetail; isHR: boolean }

export function HrDecision({ session, isHR }: ResultProps) {
  const cache = useQueryClient()
  const [editing, setEditing] = useState(false)
  const [choice, setChoice] = useState<DecisionInput["decision"]>()
  const [note, setNote] = useState("")
  const [confirm, setConfirm] = useState(false)
  const save = useMutation({
    mutationFn: async (body: DecisionInput) =>
      (
        await SessionsService.setDecision({
          path: { session_id: session.id },
          body,
        })
      ).data,
    onSuccess: async (data) => {
      await cache.cancelQueries({ queryKey: ["sessions", "detail", data.id] })
      cache.setQueryData(["sessions", "detail", data.id], data)
      setEditing(false)
      for (const queryKey of [
        ["sessions", "list"],
        ["candidates"],
        ["dashboard"],
      ]) {
        void cache.invalidateQueries({ queryKey })
      }
    },
    onError: () => {
      void cache.invalidateQueries({
        queryKey: ["sessions", "detail", session.id],
      })
    },
    onSettled: () => setConfirm(false),
  })
  const recorded = session.hr_decision
  const pending = recorded === "pending"
  const normalizedNote = note.trim() || null
  const changed =
    choice !== session.hr_decision ||
    normalizedNote !== (session.hr_note ?? null)
  const canSave = !!choice && !save.isPending && (pending || changed)
  const candidate = `${session.candidate.full_name} · ${session.job_position.title}`
  const decision = choice === "pass" ? "Pass" : "Fail"
  const current = recorded === "pass" ? "Pass" : "Fail"
  return (
    <Card className="gap-4 px-5">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">HR decision</h2>
        <Badge variant={pending ? "secondary" : "default"}>
          {pending ? "Pending" : current}
        </Badge>
      </div>
      {!pending && (
        <div className="space-y-2">
          <p className="whitespace-pre-wrap">{session.hr_note || "No note"}</p>
          <p className="text-sm text-muted-foreground">
            Recorded by {session.decided_by_name ?? session.decided_by}{" "}
            {session.decided_at && (
              <time dateTime={session.decided_at}>
                · {new Date(session.decided_at).toLocaleString()}
              </time>
            )}
          </p>
        </div>
      )}
      {isHR && !pending && !editing && (
        <Button
          variant="outline"
          onClick={() => {
            save.reset()
            setChoice(recorded)
            setNote(session.hr_note ?? "")
            setEditing(true)
          }}
        >
          Change decision
        </Button>
      )}
      {(pending || editing) && isHR && (
        <>
          <fieldset className="flex gap-5" disabled={save.isPending}>
            <legend className="sr-only">Decision</legend>
            {(["pass", "fail"] as const).map((value) => (
              <label key={value} className="flex items-center gap-2">
                <input
                  type="radio"
                  name="decision"
                  checked={choice === value}
                  onChange={() => setChoice(value)}
                />
                {value === "pass" ? "Pass" : "Fail"}
              </label>
            ))}
          </fieldset>
          <label className="grid gap-2 text-sm">
            Note (optional)
            <textarea
              className="min-h-24 rounded-md border bg-background p-3"
              value={note}
              onChange={(event) => setNote(event.target.value)}
              disabled={save.isPending}
            />
          </label>
          {save.isError && (
            <p role="alert">Could not save your decision. Please try again.</p>
          )}
          <div className="flex flex-wrap gap-2">
            {editing && (
              <Button
                variant="outline"
                disabled={save.isPending}
                onClick={() => setEditing(false)}
              >
                Cancel
              </Button>
            )}
            <Button disabled={!canSave} onClick={() => setConfirm(true)}>
              {editing ? "Save changes" : "Submit decision"}
            </Button>
          </div>
          <Dialog open={confirm} onOpenChange={setConfirm}>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>
                  {editing ? "Confirm decision change" : "Confirm decision"}
                </DialogTitle>
                <DialogDescription className="[overflow-wrap:anywhere]">
                  {!editing
                    ? `Record ${decision} for ${candidate}?`
                    : choice === session.hr_decision
                      ? `Update the note for ${candidate}?`
                      : `Change the decision from ${current} to ${decision} for ${candidate}?`}
                  {editing && (
                    <span className="mt-2 block">
                      {choice === session.hr_decision
                        ? "The previous note will be overwritten."
                        : "The previous decision and note will be overwritten."}{" "}
                      This cannot be undone.
                    </span>
                  )}
                </DialogDescription>
              </DialogHeader>
              <DialogFooter>
                <Button
                  variant="outline"
                  disabled={save.isPending}
                  onClick={() => setConfirm(false)}
                >
                  Cancel
                </Button>
                <Button
                  disabled={!canSave}
                  onClick={() =>
                    choice &&
                    save.mutate({ decision: choice, note: normalizedNote })
                  }
                >
                  Confirm
                </Button>
              </DialogFooter>
            </DialogContent>
          </Dialog>
        </>
      )}
    </Card>
  )
}
