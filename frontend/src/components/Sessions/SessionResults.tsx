import type { ReactNode } from "react"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { EvaluationReport } from "./EvaluationReport"
import { HrDecision, type ResultProps } from "./HrDecision"
import { InterviewTranscript } from "./InterviewTranscript"

export function SessionResults({
  session,
  isHR,
  children,
}: ResultProps & { children: ReactNode }) {
  if (session.status !== "completed") return children
  return (
    <Tabs defaultValue="results" className="gap-5">
      <TabsList>
        <TabsTrigger value="results">Results</TabsTrigger>
        <TabsTrigger value="details">Session details</TabsTrigger>
      </TabsList>
      <TabsContent
        value="results"
        className="grid min-w-0 items-start gap-5 [overflow-wrap:anywhere] lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]"
      >
        <InterviewTranscript sessionId={session.id} />
        <div className="grid min-w-0 gap-5">
          <EvaluationReport session={session} isHR={isHR} />
          <HrDecision session={session} isHR={isHR} />
        </div>
      </TabsContent>
      <TabsContent value="details" className="flex min-w-0 flex-col gap-6">
        {children}
      </TabsContent>
    </Tabs>
  )
}
