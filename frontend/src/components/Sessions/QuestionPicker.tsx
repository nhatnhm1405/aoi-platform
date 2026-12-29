import { useQuery } from "@tanstack/react-query"
import { Plus } from "lucide-react"
import { useState } from "react"

import { type QuestionPublic, QuestionsService } from "@/client"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet"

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

export function QuestionPicker({
  positionId,
  selectedIds,
  disabled,
  onAdd,
}: {
  positionId: string
  selectedIds: string[]
  disabled: boolean
  onAdd: (questions: QuestionPublic[]) => void
}) {
  const [open, setOpen] = useState(false)
  const [search, setSearch] = useState("")
  const [picked, setPicked] = useState<QuestionPublic[]>([])
  const options = useQuery({
    queryKey: ["questions", "session-options", positionId],
    queryFn: () => loadQuestions(positionId),
    enabled: open,
  })
  function openChange(next: boolean) {
    setOpen(next)
    setSearch("")
    setPicked([])
  }
  const available = options.data?.filter(
    (question) =>
      !selectedIds.includes(question.id) &&
      `${question.content} ${question.skill}`
        .toLowerCase()
        .includes(search.toLowerCase()),
  )
  return (
    <Sheet open={open} onOpenChange={openChange}>
      <SheetTrigger asChild>
        <Button variant="outline" disabled={disabled}>
          <Plus />
          Add questions
        </Button>
      </SheetTrigger>
      <SheetContent className="w-full gap-0 sm:max-w-lg">
        <SheetHeader>
          <SheetTitle>Add questions</SheetTitle>
          <SheetDescription>
            Tick the questions to add to this session.
          </SheetDescription>
          <Input
            className="mt-2"
            aria-label="Search available questions"
            placeholder="Search questions or skills"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </SheetHeader>
        <section
          className="min-h-0 flex-1 divide-y overflow-y-auto border-y"
          aria-label="Available questions"
        >
          {options.isPending && <p className="p-4">Loading questions...</p>}
          {options.isError && (
            <p role="alert" className="p-4">
              Unable to load questions.{" "}
              <Button variant="link" onClick={() => options.refetch()}>
                Retry questions
              </Button>
            </p>
          )}
          {available?.map((question) => (
            <label
              key={question.id}
              htmlFor={`pick-${question.id}`}
              className="flex min-w-0 cursor-pointer items-start gap-3 px-4 py-3 text-sm hover:bg-muted"
            >
              <Checkbox
                id={`pick-${question.id}`}
                className="mt-0.5"
                checked={picked.some((item) => item.id === question.id)}
                onCheckedChange={(checked) =>
                  setPicked(
                    checked
                      ? [...picked, question]
                      : picked.filter((item) => item.id !== question.id),
                  )
                }
              />
              <span className="grid min-w-0 gap-1">
                <span className="line-clamp-3 [overflow-wrap:anywhere]">
                  {question.content}
                </span>
                <span className="truncate text-muted-foreground">
                  {question.skill} · {question.difficulty}
                </span>
              </span>
            </label>
          ))}
          {available?.length === 0 && (
            <p className="p-4 text-sm text-muted-foreground">
              No matching active questions.
            </p>
          )}
        </section>
        <SheetFooter>
          <Button
            disabled={picked.length === 0}
            onClick={() => {
              onAdd(picked)
              openChange(false)
            }}
          >
            {picked.length === 0
              ? "Add selected"
              : `Add selected (${picked.length})`}
          </Button>
        </SheetFooter>
      </SheetContent>
    </Sheet>
  )
}
