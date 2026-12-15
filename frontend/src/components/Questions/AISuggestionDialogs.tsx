import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import {
  type JobPositionPublic,
  type QuestionPublic,
  QuestionsService,
} from "@/client"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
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
import { difficultyLabels, selectClass } from "./QuestionDialogs"

export function GenerateQuestions({
  positions,
  initialPosition,
  onClose,
  onGenerated,
}: {
  positions: JobPositionPublic[]
  initialPosition?: string
  onClose: () => void
  onGenerated: (positionId: string) => void
}) {
  const cache = useQueryClient()
  const [positionId, setPositionId] = useState(initialPosition ?? "")
  const [replaceDrafts, setReplaceDrafts] = useState(false)
  const [count, setCount] = useState("5")
  const [skill, setSkill] = useState("")
  const [difficulty, setDifficulty] = useState<
    QuestionPublic["difficulty"] | ""
  >("")
  const [error, setError] = useState("")
  const mutation = useMutation({
    mutationFn: () =>
      QuestionsService.suggestQuestions({
        body: {
          job_position_id: positionId,
          count: Number(count),
          replace_drafts: replaceDrafts,
          skill: skill.trim() || undefined,
          difficulty: difficulty || undefined,
        },
      }),
    onError: handleError.bind(setError),
    onSuccess: async () => {
      await cache.invalidateQueries({ queryKey: ["questions"] })
      onGenerated(positionId)
      onClose()
    },
  })
  const canGenerate =
    !!positionId &&
    Number.isInteger(Number(count)) &&
    Number(count) >= 1 &&
    Number(count) <= 10 &&
    !mutation.isPending
  return (
    <Dialog
      open
      onOpenChange={(open) => !open && !mutation.isPending && onClose()}
    >
      <DialogContent className="max-h-[85dvh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Generate AI questions</DialogTitle>
          <DialogDescription>
            Create drafts from the job description. Review and approve each
            question before using it in an interview.
          </DialogDescription>
        </DialogHeader>
        <form
          className="grid min-w-0 gap-4"
          onSubmit={(event) => {
            event.preventDefault()
            if (canGenerate) {
              setError("")
              mutation.mutate()
            }
          }}
        >
          <label htmlFor="ai-position" className="grid min-w-0 gap-2">
            Position
            <select
              id="ai-position"
              aria-label="Position"
              className={selectClass}
              required
              disabled={mutation.isPending}
              value={positionId}
              onChange={(e) => {
                setPositionId(e.target.value)
                setReplaceDrafts(false)
              }}
            >
              <option value="">Select a position</option>
              {positions.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.title}
                  {p.status === "closed" ? " (Closed)" : ""}
                </option>
              ))}
            </select>
          </label>
          <label htmlFor="ai-count" className="grid gap-2">
            Number of questions
            <Input
              id="ai-count"
              type="number"
              min={1}
              max={10}
              step={1}
              required
              disabled={mutation.isPending}
              value={count}
              onChange={(e) => setCount(e.target.value)}
            />
          </label>
          <label htmlFor="ai-skill" className="grid gap-2">
            Skill (optional)
            <Input
              id="ai-skill"
              maxLength={100}
              disabled={mutation.isPending}
              value={skill}
              onChange={(e) => setSkill(e.target.value)}
            />
          </label>
          <label htmlFor="ai-difficulty" className="grid gap-2">
            Difficulty (optional)
            <select
              id="ai-difficulty"
              aria-label="Difficulty (optional)"
              className={selectClass}
              disabled={mutation.isPending}
              value={difficulty}
              onChange={(e) =>
                setDifficulty(e.target.value as typeof difficulty)
              }
            >
              <option value="">Let AI choose</option>
              {Object.entries(difficultyLabels).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <div className="grid gap-2">
            <label htmlFor="ai-replace" className="flex items-center gap-2">
              <Checkbox
                id="ai-replace"
                checked={replaceDrafts}
                disabled={!positionId || mutation.isPending}
                onCheckedChange={(checked) =>
                  setReplaceDrafts(checked === true)
                }
                aria-describedby={
                  replaceDrafts ? "ai-replace-warning" : undefined
                }
              />
              Replace existing AI drafts
            </label>
            {replaceDrafts && (
              <p
                id="ai-replace-warning"
                role="status"
                className="rounded-md bg-muted p-3 text-sm"
              >
                This will replace all AI drafts for this position, including
                edited drafts. Approved questions and questions in use will be
                kept.
              </p>
            )}
          </div>
          {mutation.isPending && (
            <p role="status">Generating questions. This may take a minute...</p>
          )}
          {error && (
            <p role="alert" className="break-words text-destructive">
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
            <Button type="submit" disabled={!canGenerate}>
              {mutation.isPending
                ? "Generating..."
                : replaceDrafts
                  ? "Regenerate questions"
                  : "Generate questions"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function ApproveQuestion({
  question,
  onClose,
}: {
  question: QuestionPublic
  onClose: () => void
}) {
  const cache = useQueryClient()
  const [error, setError] = useState("")
  const mutation = useMutation({
    mutationFn: () =>
      QuestionsService.approveQuestion({ path: { question_id: question.id } }),
    onError: (error) => {
      handleError.call(setError, error)
      // Refresh a draft that another HR may already have approved or deleted.
      void cache.invalidateQueries({ queryKey: ["questions"] })
    },
    onSuccess: async () => {
      await cache.invalidateQueries({ queryKey: ["questions"] })
      onClose()
    },
  })
  return (
    <Dialog
      open
      onOpenChange={(open) => !open && !mutation.isPending && onClose()}
    >
      <DialogContent className="max-h-[85dvh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Approve question</DialogTitle>
          <DialogDescription>
            Approved questions become active and available for interview
            selection.
          </DialogDescription>
        </DialogHeader>
        <p className="min-w-0 whitespace-pre-wrap [overflow-wrap:anywhere]">
          {question.content}
        </p>
        <p className="text-sm text-muted-foreground [overflow-wrap:anywhere]">
          {question.skill} · {difficultyLabels[question.difficulty]}
        </p>
        {error && (
          <p role="alert" className="break-words text-destructive">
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
            disabled={mutation.isPending}
            onClick={() => {
              setError("")
              mutation.mutate()
            }}
          >
            {mutation.isPending ? "Approving..." : "Approve"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
