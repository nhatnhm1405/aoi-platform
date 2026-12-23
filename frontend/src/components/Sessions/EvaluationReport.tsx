import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { SessionsService } from "@/client"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import type { ResultProps } from "./HrDecision"

export function EvaluationReport({ session, isHR }: ResultProps) {
  const cache = useQueryClient()
  const path = { session_id: session.id }
  const report = useQuery({
    queryKey: ["sessions", "evaluation", session.id, session.evaluation_status],
    queryFn: async () => (await SessionsService.getEvaluation({ path })).data,
    // The detail page already polls while it knows about a running job.
    refetchInterval: (query) =>
      session.evaluation_status !== "processing" &&
      query.state.data?.status === "processing"
        ? 3000
        : false,
  })
  const refresh = async () => {
    await Promise.all(
      [
        ["sessions", "detail", session.id],
        ["sessions", "evaluation", session.id],
        ["sessions", "list"],
        ["dashboard"],
      ].map((queryKey) => cache.invalidateQueries({ queryKey })),
    )
  }
  const retry = useMutation({
    mutationFn: () => SessionsService.retryEvaluation({ path }),
    onSettled: refresh,
  })
  const data = report.data
  const status = data ? data.status : session.evaluation_status
  return (
    <Card className="gap-4 px-5">
      <h2 className="text-lg font-semibold">AI evaluation</h2>
      {report.isError ? (
        <p role="alert">
          Could not load evaluation.{" "}
          <Button variant="link" onClick={() => report.refetch()}>
            Reload evaluation
          </Button>
        </p>
      ) : status === "processing" || retry.isPending ? (
        <p role="status">Evaluation in progress…</p>
      ) : status === "failed" ? (
        <>
          <p>AI evaluation failed. The transcript is still available.</p>
          {isHR && (
            <Button variant="outline" onClick={() => retry.mutate()}>
              Retry evaluation
            </Button>
          )}
          {retry.isError && (
            <p role="alert">Could not restart evaluation. Please try again.</p>
          )}
        </>
      ) : !data ? (
        <p>Loading evaluation…</p>
      ) : data.status === null ? (
        <p>
          {data.answered_count === 0
            ? "Not enough data to evaluate. No answers were recorded."
            : "Evaluation unavailable."}
        </p>
      ) : (
        <>
          <div className="flex items-baseline justify-between gap-2">
            <span>Overall score</span>
            <strong className="text-2xl tabular-nums">
              {data.overall_score}
              <span className="text-sm text-muted-foreground"> / 10</span>
            </strong>
          </div>
          {data.scores.map((item) => (
            <div key={item.criterion_id} className="border-t pt-3">
              <div className="flex justify-between gap-2 font-medium">
                <span>{item.name}</span>
                <span className="shrink-0">{item.score} / 10</span>
              </div>
              <p className="text-xs text-muted-foreground">
                Weight {item.weight_percent}%
              </p>
              {item.comment && (
                <p className="mt-2 whitespace-pre-wrap text-sm">
                  {item.comment}
                </p>
              )}
            </div>
          ))}
          <div className="border-t pt-3">
            <h3 className="font-medium">Overall feedback</h3>
            <p className="mt-2 whitespace-pre-wrap text-sm">{data.feedback}</p>
            {data.completed_at && (
              <p className="mt-3 text-xs text-muted-foreground">
                Evaluated {new Date(data.completed_at).toLocaleString()}
              </p>
            )}
          </div>
        </>
      )}
    </Card>
  )
}
