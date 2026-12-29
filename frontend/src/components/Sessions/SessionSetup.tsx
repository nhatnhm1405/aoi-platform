import { Check } from "lucide-react"

import type { SessionDetail } from "@/client"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { SessionCriteria } from "./SessionCriteria"
import { SessionQuestions } from "./SessionQuestions"
import { SessionSettings } from "./SessionSettings"

/** What a tab shows: `missing` is empty when that part is ready. */
export type PanelState = { unsaved: boolean; missing: string }

export type PanelProps = {
  session: SessionDetail
  canWrite: boolean
  onSaved: (session: SessionDetail) => void
  /** Must be stable: panels call it from an effect. */
  onState: (label: string, state: PanelState) => void
}

const panels = [
  { label: "Settings", Panel: SessionSettings },
  { label: "Questions", Panel: SessionQuestions },
  { label: "Criteria", Panel: SessionCriteria },
]

export function SessionSetup({
  tab,
  onTab,
  states,
  ...props
}: PanelProps & {
  tab: string
  onTab: (tab: string) => void
  states: Record<string, PanelState>
}) {
  // Completed sessions already show this inside a "Session details" tab.
  if (props.session.status === "completed")
    return panels.map(({ label, Panel }) => (
      <div key={label} className="grid min-w-0 gap-3">
        <h2 className="text-lg font-semibold">{label}</h2>
        <Panel {...props} />
      </div>
    ))
  return (
    <Tabs value={tab} onValueChange={onTab} className="min-w-0 gap-4">
      <TabsList className="w-full sm:w-fit">
        {panels.map(({ label }) => (
          <TabsTrigger
            key={label}
            value={label}
            className="gap-1 px-1 sm:gap-1.5 sm:px-4"
          >
            {label}
            {props.canWrite && states[label] && <TabState {...states[label]} />}
          </TabsTrigger>
        ))}
      </TabsList>
      {panels.map(({ label, Panel }) => (
        // Hidden tabs stay mounted so that unsaved edits survive.
        <TabsContent
          key={label}
          value={label}
          forceMount
          className="min-w-0 data-[state=inactive]:hidden"
        >
          <Panel {...props} />
        </TabsContent>
      ))}
    </Tabs>
  )
}

function TabState({ unsaved, missing }: PanelState) {
  return (
    <>
      {missing ? (
        <span className="text-xs text-amber-700 dark:text-amber-400">
          {missing}
        </span>
      ) : (
        <>
          <Check className="text-primary" aria-hidden="true" />
          <span className="sr-only">ready</span>
        </>
      )}
      {unsaved && (
        <>
          <span
            className="size-2 shrink-0 rounded-full bg-amber-500"
            aria-hidden="true"
          />
          <span className="sr-only">unsaved changes</span>
        </>
      )}
    </>
  )
}
