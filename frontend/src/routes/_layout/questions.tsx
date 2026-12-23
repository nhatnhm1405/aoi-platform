import { useQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { useState } from "react"

import {
  type JobPositionPublic,
  JobPositionsService,
  type QuestionPublic,
  QuestionsService,
} from "@/client"
import {
  ApproveQuestion,
  GenerateQuestions,
} from "@/components/Questions/AISuggestionDialogs"
import {
  DeleteQuestion,
  difficultyLabels,
  QuestionDetails,
  QuestionForm,
  selectClass,
  statusLabels,
} from "@/components/Questions/QuestionDialogs"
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

export const Route = createFileRoute("/_layout/questions")({
  component: Questions,
  beforeLoad: ({ context }) => requireRole(context.currentUser, "admin", "hr"),
  head: () => ({ meta: [{ title: "Question Bank - AOI" }] }),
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

function Questions() {
  const { currentUser } = Route.useRouteContext()
  const canWrite = currentUser.role === "hr"
  const [search, setSearch] = useState("")
  const [skill, setSkill] = useState("")
  const [scope, setScope] = useState("")
  const [difficulty, setDifficulty] = useState<
    QuestionPublic["difficulty"] | ""
  >("")
  const [status, setStatus] = useState<QuestionPublic["status"] | "">("")
  const [source, setSource] = useState<QuestionPublic["source"] | "">("")
  const [page, setPage] = useState(0)
  const [form, setForm] = useState<{ question: QuestionPublic | null } | null>(
    null,
  )
  const [viewing, setViewing] = useState<QuestionPublic | null>(null)
  const [deleting, setDeleting] = useState<QuestionPublic | null>(null)
  const [generating, setGenerating] = useState(false)
  const [approving, setApproving] = useState<QuestionPublic | null>(null)
  const positions = useQuery({
    queryKey: ["job-positions", "question-options"],
    queryFn: loadPositions,
  })
  const questions = useQuery({
    queryKey: [
      "questions",
      "list",
      search,
      skill,
      scope,
      difficulty,
      status,
      source,
      page,
    ],
    queryFn: async () =>
      (
        await QuestionsService.listQuestions({
          query: {
            skip: page * 50,
            limit: 50,
            q: search || undefined,
            skill: skill.trim() || undefined,
            job_position_id: scope && scope !== "shared" ? scope : undefined,
            shared: scope === "shared" ? true : undefined,
            difficulty: difficulty || undefined,
            status: status || undefined,
            source: source || undefined,
          },
        })
      ).data,
  })
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Question Bank</h1>
          <p className="text-muted-foreground">
            Reusable questions for candidate interviews
          </p>
        </div>
        {canWrite && (
          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              disabled={!positions.isSuccess}
              onClick={() => setGenerating(true)}
            >
              Generate AI questions
            </Button>
            <Button
              disabled={!positions.isSuccess}
              onClick={() => setForm({ question: null })}
            >
              Add question
            </Button>
          </div>
        )}
      </div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <Input
          aria-label="Search questions"
          placeholder="Search content or skill"
          maxLength={200}
          value={search}
          onChange={(e) => {
            setSearch(e.target.value)
            setPage(0)
          }}
        />
        <Input
          aria-label="Filter by skill"
          placeholder="Exact skill"
          maxLength={100}
          value={skill}
          onChange={(e) => {
            setSkill(e.target.value)
            setPage(0)
          }}
        />
        <select
          aria-label="Filter by position"
          className={selectClass}
          disabled={!positions.isSuccess}
          value={scope}
          onChange={(e) => {
            setScope(e.target.value)
            setPage(0)
          }}
        >
          <option value="">All positions and shared</option>
          <option value="shared">Shared only</option>
          {positions.data?.map((p) => (
            <option key={p.id} value={p.id}>
              {p.title}
              {p.status === "closed" ? " (Closed)" : ""}
            </option>
          ))}
        </select>
        <select
          aria-label="Filter by difficulty"
          className={selectClass}
          value={difficulty}
          onChange={(e) => {
            setDifficulty(e.target.value as typeof difficulty)
            setPage(0)
          }}
        >
          <option value="">All difficulties</option>
          {Object.entries(difficultyLabels).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
        <select
          aria-label="Filter by status"
          className={selectClass}
          value={status}
          onChange={(e) => {
            setStatus(e.target.value as typeof status)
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
        <select
          aria-label="Filter by source"
          className={selectClass}
          value={source}
          onChange={(e) => {
            setSource(e.target.value as typeof source)
            setPage(0)
          }}
        >
          <option value="">All sources</option>
          <option value="manual">Manual</option>
          <option value="ai">AI</option>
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
      {questions.isPending && <p>Loading questions...</p>}
      {questions.isError && (
        <p role="alert" className="text-destructive">
          Unable to load questions.{" "}
          <Button variant="link" onClick={() => questions.refetch()}>
            Retry questions
          </Button>
        </p>
      )}
      {questions.data && (
        <>
          <div className="min-w-0">
            <Table>
              <TableHeader>
                <TableRow>
                  {[
                    "Content",
                    "Skill",
                    "Difficulty",
                    "Position",
                    "Status",
                    "Source",
                    "Actions",
                  ].map((title) => (
                    <TableHead key={title}>{title}</TableHead>
                  ))}
                </TableRow>
              </TableHeader>
              <TableBody>
                {questions.data.data.map((question) => (
                  <TableRow key={question.id}>
                    <TableCell
                      className="max-w-64 truncate font-medium"
                      title={question.content}
                    >
                      {question.content}
                    </TableCell>
                    <TableCell
                      className="max-w-36 truncate"
                      title={question.skill}
                    >
                      {question.skill}
                    </TableCell>
                    <TableCell>
                      {difficultyLabels[question.difficulty]}
                    </TableCell>
                    <TableCell className="max-w-48 truncate">
                      {question.job_position_id
                        ? (positions.data?.find(
                            (p) => p.id === question.job_position_id,
                          )?.title ?? "Unavailable position")
                        : "Shared"}
                    </TableCell>
                    <TableCell>
                      <Badge variant="secondary">
                        {statusLabels[question.status]}
                      </Badge>
                    </TableCell>
                    <TableCell>
                      {question.source === "manual" ? "Manual" : "AI"}
                    </TableCell>
                    <TableCell>
                      <div className="flex flex-wrap gap-2">
                        {canWrite && question.status === "draft" && (
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => setApproving(question)}
                          >
                            Approve
                          </Button>
                        )}
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => setViewing(question)}
                        >
                          View
                        </Button>
                        {canWrite && (
                          <>
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={!positions.isSuccess}
                              onClick={() => setForm({ question })}
                            >
                              Edit
                            </Button>
                            <Button
                              size="sm"
                              variant="destructive"
                              onClick={() => setDeleting(question)}
                            >
                              Delete
                            </Button>
                          </>
                        )}
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
                {questions.data.data.length === 0 && (
                  <TableRow>
                    <TableCell
                      colSpan={7}
                      className="text-center text-muted-foreground"
                    >
                      No questions found.
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
            <span>
              {questions.data.count} questions · Page {page + 1} of{" "}
              {Math.max(1, Math.ceil(questions.data.count / 50))}
            </span>
            <div className="flex gap-2">
              <Button
                variant="outline"
                disabled={page === 0}
                onClick={() => setPage(page - 1)}
              >
                Previous
              </Button>
              <Button
                variant="outline"
                disabled={(page + 1) * 50 >= questions.data.count}
                onClick={() => setPage(page + 1)}
              >
                Next
              </Button>
            </div>
          </div>
        </>
      )}
      {form && (
        <QuestionForm
          question={form.question}
          positions={positions.data ?? []}
          onClose={() => setForm(null)}
          onSaved={() => setPage(0)}
        />
      )}
      {viewing && (
        <QuestionDetails
          question={viewing}
          positions={positions.data ?? []}
          onClose={() => setViewing(null)}
        />
      )}
      {deleting && (
        <DeleteQuestion
          question={deleting}
          onClose={() => setDeleting(null)}
          onDeleted={() => setPage(0)}
        />
      )}
      {generating && positions.data && (
        <GenerateQuestions
          positions={positions.data}
          initialPosition={scope && scope !== "shared" ? scope : undefined}
          onClose={() => setGenerating(false)}
          onGenerated={(positionId) => {
            setScope(positionId)
            setSource("ai")
            setStatus("draft")
            setSearch("")
            setSkill("")
            setDifficulty("")
            setPage(0)
          }}
        />
      )}
      {approving && (
        <ApproveQuestion
          question={approving}
          onClose={() => setApproving(null)}
        />
      )}
    </div>
  )
}
