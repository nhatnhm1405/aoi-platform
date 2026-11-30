import { useMutation, useQuery } from "@tanstack/react-query"
import { useState } from "react"

import {
  type QuestionPublic,
  QuestionsService,
  type SessionDetail,
  type SessionQuestionPublic,
  SessionsService,
} from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { handleError } from "@/utils"

async function loadQuestions(positionId: string) {
  const pages = await Promise.all(
    [{ shared: true }, { job_position_id: positionId }].map(async (scope) => {
      const questions: QuestionPublic[] = []
      let skip = 0
      while (true) {
        const { data } = await QuestionsService.listQuestions({
          query: { ...scope, status: "active", limit: 200, skip },
        })
        questions.push(...data.data)
        skip += data.data.length
        if (skip >= data.count || data.data.length === 0) return questions
      }
    }),
  )
  return pages.flat()
}

export function SessionQuestions({
  session,
  canWrite,
  onSaved,
}: {
  session: SessionDetail
  canWrite: boolean
  onSaved: (session: SessionDetail) => void
}) {
  const [selected, setSelected] = useState<SessionQuestionPublic[]>(
    session.questions,
  )
  const [search, setSearch] = useState("")
  const [error, setError] = useState("")
  const [saved, setSaved] = useState(false)
  const options = useQuery({
    queryKey: ["questions", "session-options", session.job_position.id],
    queryFn: () => loadQuestions(session.job_position.id),
    enabled: canWrite,
  })
  const mutation = useMutation({
    mutationFn: () =>
      SessionsService.setSessionQuestions({
        path: { session_id: session.id },
        body: {
          question_ids: selected.map((question) => question.question_id),
        },
      }),
    onError: (err: Error) => {
      handleError.call(setError, err)
      void options.refetch()
    },
    onSuccess: ({ data }) => {
      setSelected(data.questions)
      setSaved(true)
      onSaved(data)
    },
  })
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
  const available = options.data?.filter(
    (question) =>
      !selected.some((item) => item.question_id === question.id) &&
      `${question.content} ${question.skill}`
        .toLowerCase()
        .includes(search.toLowerCase()),
  )
  return (
    <section
      className="grid min-w-0 gap-4 rounded-xl border p-4"
      aria-label="Session questions"
    >
      <div>
        <h2 className="text-lg font-semibold">Questions</h2>
        <p className="text-sm text-muted-foreground">
          {selected.length} selected · {session.question_count} to be asked, in
          this order
        </p>
      </div>
      {session.question_count > selected.length && (
        <p className="text-sm text-amber-700 dark:text-amber-400">
          Select at least {session.question_count} questions before opening the
          session.
        </p>
      )}
      <ol className="grid gap-3" aria-label="Selected questions">
        {selected.map((question, index) => (
          <li
            key={question.question_id}
            className="grid min-w-0 gap-2 rounded-md border p-3"
          >
            <p className="whitespace-pre-wrap [overflow-wrap:anywhere]">
              {index + 1}. {question.content}
            </p>
            <div className="flex flex-wrap gap-2">
              <Badge
                variant="secondary"
                className="max-w-full whitespace-normal [overflow-wrap:anywhere]"
              >
                {question.skill}
              </Badge>
              <Badge variant="outline">{question.difficulty}</Badge>
            </div>
            {canWrite && (
              <div className="flex flex-wrap gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  disabled={mutation.isPending || index === 0}
                  aria-label={`Move question ${index + 1} up`}
                  onClick={() => move(index, -1)}
                >
                  Up
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={mutation.isPending || index === selected.length - 1}
                  aria-label={`Move question ${index + 1} down`}
                  onClick={() => move(index, 1)}
                >
                  Down
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={mutation.isPending}
                  aria-label={`Remove question ${index + 1}`}
                  onClick={() =>
                    change(
                      selected.filter(
                        (item) => item.question_id !== question.question_id,
                      ),
                    )
                  }
                >
                  Remove
                </Button>
              </div>
            )}
          </li>
        ))}
      </ol>
      {selected.length === 0 && (
        <p className="text-sm text-muted-foreground">No questions selected.</p>
      )}
      {canWrite && (
        <>
          <Input
            aria-label="Search available questions"
            placeholder="Search questions or skills"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
          {options.isPending && <p>Loading questions...</p>}
          {options.isError && (
            <p role="alert">
              Unable to load questions.{" "}
              <Button variant="link" onClick={() => options.refetch()}>
                Retry questions
              </Button>
            </p>
          )}
          <section
            className="grid max-h-80 gap-3 overflow-y-auto"
            aria-label="Available questions"
          >
            {available?.map((question) => (
              <div
                key={question.id}
                className="grid min-w-0 gap-2 rounded-md border p-3"
              >
                <p className="whitespace-pre-wrap [overflow-wrap:anywhere]">
                  {question.content}
                </p>
                <p className="text-sm text-muted-foreground [overflow-wrap:anywhere]">
                  {question.skill} · {question.difficulty}
                </p>
                <Button
                  size="sm"
                  variant="outline"
                  className="justify-self-start"
                  disabled={mutation.isPending}
                  onClick={() =>
                    change([
                      ...selected,
                      {
                        question_id: question.id,
                        order_no: selected.length + 1,
                        content: question.content,
                        skill: question.skill,
                        difficulty: question.difficulty,
                      },
                    ])
                  }
                >
                  Add question
                </Button>
              </div>
            ))}
            {available?.length === 0 && (
              <p className="text-sm text-muted-foreground">
                No matching active questions. Approved AI questions appear here
                after refreshing.
              </p>
            )}
          </section>
          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              disabled={options.isFetching}
              onClick={() => options.refetch()}
            >
              Refresh questions
            </Button>
            <Button
              disabled={mutation.isPending}
              onClick={() => {
                setError("")
                setSaved(false)
                mutation.mutate()
              }}
            >
              {mutation.isPending ? "Saving..." : "Save questions"}
            </Button>
          </div>
        </>
      )}
      {error && (
        <p role="alert" className="text-destructive">
          {error}
        </p>
      )}
      {saved && <p role="status">Questions saved.</p>}
    </section>
  )
}
