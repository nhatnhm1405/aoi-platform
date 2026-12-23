import { useQuery } from "@tanstack/react-query"
import { SessionsService } from "@/client"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"

export function InterviewTranscript({ sessionId }: { sessionId: string }) {
  const transcript = useQuery({
    queryKey: ["sessions", "transcript", sessionId],
    queryFn: async () =>
      (await SessionsService.getTranscript({ path: { session_id: sessionId } }))
        .data,
  })
  return (
    <Card className="min-w-0 gap-4 px-5">
      <h2 className="text-lg font-semibold">Interview transcript</h2>
      {transcript.isPending && <p>Loading transcript…</p>}
      {transcript.isError && (
        <p role="alert">
          Could not load transcript.{" "}
          <Button variant="link" onClick={() => transcript.refetch()}>
            Retry transcript
          </Button>
        </p>
      )}
      {transcript.data?.groups.length === 0 && <p>No questions were asked.</p>}
      {transcript.data?.groups.map((group) => (
        <details key={group.question_id} open className="border-t pt-4">
          <summary className="cursor-pointer font-medium">
            Question {group.order_no}
          </summary>
          {group.turns.map((turn) => (
            <div
              key={turn.turn_no}
              className={turn.is_follow_up ? "mt-4 border-l-2 pl-4" : "mt-3"}
            >
              {turn.is_follow_up && (
                <p className="mb-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">
                  Follow-up
                </p>
              )}
              <p className="whitespace-pre-wrap">{turn.question_text}</p>
              <div className="mt-2 rounded-lg bg-muted/60 p-3">
                {turn.answer_mode && (
                  <p className="mb-1 text-xs font-medium text-muted-foreground">
                    {turn.answer_mode === "voice" ? "Voice" : "Text"} answer
                  </p>
                )}
                <p className="whitespace-pre-wrap text-sm">
                  {turn.answer_text ?? "No answer"}
                </p>
              </div>
            </div>
          ))}
        </details>
      ))}
    </Card>
  )
}
