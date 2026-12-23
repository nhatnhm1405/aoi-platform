import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import {
  type JobPositionPublic,
  type QuestionPublic,
  QuestionsService,
} from "@/client"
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

export const difficultyLabels = { easy: "Easy", medium: "Medium", hard: "Hard" }
export const statusLabels = {
  draft: "Draft",
  active: "Active",
  archived: "Archived",
}
export const selectClass =
  "h-9 w-full min-w-0 rounded-md border bg-background px-3 text-sm"
const textareaClass =
  "min-h-28 w-full rounded-md border bg-background px-3 py-2 text-sm"

export function QuestionForm({
  question,
  positions,
  onClose,
  onSaved,
}: {
  question: QuestionPublic | null
  positions: JobPositionPublic[]
  onClose: () => void
  onSaved: () => void
}) {
  const cache = useQueryClient()
  const [error, setError] = useState("")
  const [form, setForm] = useState({
    content: question?.content ?? "",
    skill: question?.skill ?? "",
    difficulty: question?.difficulty ?? "medium",
    criteria: question?.criteria ?? "",
    job_position_id: question?.job_position_id ?? "",
    status: question?.status ?? "active",
  })
  const mutation = useMutation({
    mutationFn: () => {
      const body = {
        ...form,
        content: form.content.trim(),
        skill: form.skill.trim(),
        criteria: form.criteria.trim() || null,
        job_position_id: form.job_position_id || null,
      }
      if (question) {
        const { job_position_id, ...fields } = body
        return QuestionsService.updateQuestion({
          path: { question_id: question.id },
          body:
            job_position_id === question.job_position_id
              ? fields
              : { ...fields, job_position_id },
        })
      }
      return QuestionsService.createQuestion({ body })
    },
    onError: handleError.bind(setError),
    onSuccess: async () => {
      await cache.invalidateQueries({ queryKey: ["questions"] })
      onSaved()
      onClose()
    },
  })
  const canSave =
    !mutation.isPending && !!form.content.trim() && !!form.skill.trim()
  return (
    <Dialog
      open
      onOpenChange={(open) => !open && !mutation.isPending && onClose()}
    >
      <DialogContent className="max-h-[85dvh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>
            {question ? "Edit question" : "Add question"}
          </DialogTitle>
          <DialogDescription>
            Shared questions can be used across positions. Archive a question to
            stop selecting it for interviews.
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
          <label htmlFor="question-content" className="grid gap-2">
            Content
            <textarea
              id="question-content"
              aria-label="Content"
              required
              className={textareaClass}
              value={form.content}
              onChange={(e) => setForm({ ...form, content: e.target.value })}
            />
          </label>
          <label htmlFor="question-skill" className="grid gap-2">
            Skill
            <Input
              id="question-skill"
              required
              maxLength={100}
              value={form.skill}
              onChange={(e) => setForm({ ...form, skill: e.target.value })}
            />
          </label>
          <label htmlFor="question-difficulty" className="grid gap-2">
            Difficulty
            <select
              id="question-difficulty"
              aria-label="Difficulty"
              className={selectClass}
              value={form.difficulty}
              onChange={(e) =>
                setForm({
                  ...form,
                  difficulty: e.target.value as typeof form.difficulty,
                })
              }
            >
              {Object.entries(difficultyLabels).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label htmlFor="question-criteria" className="grid gap-2">
            Criteria
            <textarea
              id="question-criteria"
              className={textareaClass}
              value={form.criteria}
              onChange={(e) => setForm({ ...form, criteria: e.target.value })}
            />
          </label>
          <label htmlFor="question-position" className="grid gap-2">
            Position
            <select
              id="question-position"
              aria-label="Position"
              className={selectClass}
              value={form.job_position_id}
              onChange={(e) =>
                setForm({ ...form, job_position_id: e.target.value })
              }
            >
              <option value="">Shared (all positions)</option>
              {question?.job_position_id &&
                !positions.some((p) => p.id === question.job_position_id) && (
                  <option value={question.job_position_id}>
                    Unavailable position
                  </option>
                )}
              {positions.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.title}
                  {p.status === "closed" ? " (Closed)" : ""}
                </option>
              ))}
            </select>
          </label>
          <label htmlFor="question-status" className="grid gap-2">
            Status
            <select
              id="question-status"
              aria-label="Status"
              className={selectClass}
              value={form.status}
              onChange={(e) =>
                setForm({
                  ...form,
                  status: e.target.value as typeof form.status,
                })
              }
            >
              {Object.entries(statusLabels).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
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

export function QuestionDetails({
  question,
  positions,
  onClose,
}: {
  question: QuestionPublic
  positions: JobPositionPublic[]
  onClose: () => void
}) {
  const detail = useQuery({
    queryKey: ["questions", "detail", question.id],
    queryFn: async () =>
      (
        await QuestionsService.getQuestion({
          path: { question_id: question.id },
        })
      ).data,
  })
  const data = detail.data
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[85dvh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Question details</DialogTitle>
          <DialogDescription>
            Question content and assessment criteria.
          </DialogDescription>
        </DialogHeader>
        {detail.isPending && <p>Loading question...</p>}
        {detail.isError && (
          <p role="alert">
            Unable to load question.{" "}
            <Button variant="link" onClick={() => detail.refetch()}>
              Retry
            </Button>
          </p>
        )}
        {data && (
          <dl className="grid min-w-0 grid-cols-1 gap-3 text-sm">
            {[
              ["Content", data.content],
              ["Skill", data.skill],
              ["Difficulty", difficultyLabels[data.difficulty]],
              ["Criteria", data.criteria || "Not provided"],
              [
                "Position",
                data.job_position_id
                  ? (positions.find((p) => p.id === data.job_position_id)
                      ?.title ?? "Unavailable position")
                  : "Shared",
              ],
              ["Status", statusLabels[data.status]],
              ["Source", data.source === "manual" ? "Manual" : "AI"],
            ].map(([label, value]) => (
              <div key={label} className="min-w-0">
                <dt className="text-muted-foreground">{label}</dt>
                <dd className="whitespace-pre-wrap font-medium [overflow-wrap:anywhere]">
                  {value}
                </dd>
              </div>
            ))}
          </dl>
        )}
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Done
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

export function DeleteQuestion({
  question,
  onClose,
  onDeleted,
}: {
  question: QuestionPublic
  onClose: () => void
  onDeleted: () => void
}) {
  const cache = useQueryClient()
  const [error, setError] = useState("")
  const mutation = useMutation({
    mutationFn: () =>
      QuestionsService.deleteQuestion({ path: { question_id: question.id } }),
    onError: handleError.bind(setError),
    onSuccess: async () => {
      await cache.invalidateQueries({ queryKey: ["questions"] })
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
          <DialogTitle>Delete question</DialogTitle>
          <DialogDescription>
            Delete this question from the bank? Questions in a draft, open or
            in-progress interview cannot be deleted.
          </DialogDescription>
        </DialogHeader>
        <p className="min-w-0 line-clamp-3 text-sm [overflow-wrap:anywhere]">
          {question.content}
        </p>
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
