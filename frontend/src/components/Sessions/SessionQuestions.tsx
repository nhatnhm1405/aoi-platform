import { useMutation } from "@tanstack/react-query"
import { ArrowDown, ArrowUp, X } from "lucide-react"
import { useEffect, useState } from "react"

import { type SessionQuestionPublic, SessionsService } from "@/client"
import { Button } from "@/components/ui/button"
import { QuestionPicker } from "./QuestionPicker"
import type { PanelProps } from "./SessionSetup"
import { useSessionErrors } from "./useSessionErrors"

function ids(questions: SessionQuestionPublic[]) {
  return questions.map((question) => question.question_id)
}

export function SessionQuestions({
  session,
  canWrite,
  onSaved,
  onState,
}: PanelProps) {
  const [selected, setSelected] = useState<SessionQuestionPublic[]>(
    session.questions,
  )
  const [expanded, setExpanded] = useState<string>()
  const { errors, clearErrors, onError } = useSessionErrors(session.id)
  const [saved, setSaved] = useState(false)
  const mutation = useMutation({
    mutationFn: () =>
      SessionsService.setSessionQuestions({
        path: { session_id: session.id },
        body: { question_ids: ids(selected) },
      }),
    onError,
    onSuccess: ({ data }) => {
      setSelected(data.questions)
      setSaved(true)
      onSaved(data)
    },
  })
  const needed = Math.max(session.question_count, 1)
  const unsaved = ids(selected).join() !== ids(session.questions).join()
  const missing = selected.length < needed ? `${selected.length}/${needed}` : ""
  useEffect(
    () => onState("Questions", { unsaved, missing }),
    [onState, unsaved, missing],
  )
  function change(next: SessionQuestionPublic[]) {
    setSelected(next)
    setSaved(false)
  }
  function move(index: number, direction: number) {
    const next = [...selected]
    ;[next[index], next[index + direction]] = [
      next[index + direction],
      next[index],
    ]
    change(next)
  }
  return (
    <section className="grid min-w-0 gap-4" aria-label="Session questions">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted-foreground">
          {selected.length} selected · {session.question_count} to be asked, in
          this order
        </p>
        {canWrite && (
          <QuestionPicker
            positionId={session.job_position.id}
            selectedIds={ids(selected)}
            disabled={mutation.isPending}
            onAdd={(questions) =>
              change([
                ...selected,
                ...questions.map((question, index) => ({
                  question_id: question.id,
                  order_no: selected.length + index + 1,
                  content: question.content,
                  skill: question.skill,
                  difficulty: question.difficulty,
                })),
              ])
            }
          />
        )}
      </div>
      {canWrite && missing && (
        <p className="text-sm text-amber-700 dark:text-amber-400">
          Select at least {needed} {needed === 1 ? "question" : "questions"}.
        </p>
      )}
      {selected.length === 0 ? (
        <p className="text-sm text-muted-foreground">No questions selected.</p>
      ) : (
        <ol
          className="min-w-0 divide-y rounded-xl border"
          aria-label="Selected questions"
        >
          {selected.map((question, index) => {
            const open = expanded === question.question_id
            return (
              <li
                key={question.question_id}
                className="flex min-w-0 items-start gap-1 p-2"
              >
                <button
                  type="button"
                  aria-expanded={open}
                  className="flex min-w-0 flex-1 flex-col gap-x-3 rounded-md px-2 py-1.5 text-left text-sm hover:bg-muted sm:flex-row sm:items-baseline"
                  onClick={() =>
                    setExpanded(open ? undefined : question.question_id)
                  }
                >
                  <span
                    className={
                      open
                        ? "min-w-0 flex-1 whitespace-pre-wrap [overflow-wrap:anywhere]"
                        : "min-w-0 flex-1 truncate"
                    }
                  >
                    {index + 1}. {question.content}
                  </span>
                  <span className="min-w-0 truncate text-muted-foreground sm:max-w-48">
                    {question.skill} · {question.difficulty}
                  </span>
                </button>
                {canWrite && (
                  <div className="flex shrink-0">
                    <Button
                      size="icon"
                      variant="ghost"
                      className="size-8"
                      disabled={mutation.isPending || index === 0}
                      aria-label={`Move question ${index + 1} up`}
                      onClick={() => move(index, -1)}
                    >
                      <ArrowUp />
                    </Button>
                    <Button
                      size="icon"
                      variant="ghost"
                      className="size-8"
                      disabled={
                        mutation.isPending || index === selected.length - 1
                      }
                      aria-label={`Move question ${index + 1} down`}
                      onClick={() => move(index, 1)}
                    >
                      <ArrowDown />
                    </Button>
                    <Button
                      size="icon"
                      variant="ghost"
                      className="size-8"
                      disabled={mutation.isPending}
                      aria-label={`Remove question ${index + 1}`}
                      onClick={() =>
                        change(selected.filter((item) => item !== question))
                      }
                    >
                      <X />
                    </Button>
                  </div>
                )}
              </li>
            )
          })}
        </ol>
      )}
      {errors}
      {saved && <p role="status">Questions saved.</p>}
      {canWrite && (
        <Button
          className="justify-self-start"
          disabled={mutation.isPending}
          onClick={() => {
            clearErrors()
            setSaved(false)
            mutation.mutate()
          }}
        >
          {mutation.isPending ? "Saving..." : "Save questions"}
        </Button>
      )}
    </section>
  )
}
