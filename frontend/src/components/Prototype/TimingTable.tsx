import { Copy } from "lucide-react"
import { useState } from "react"

import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"
import type { TimingRow } from "./useLiveInterview"

const stepNames: Record<string, string> = {
  transcribe: "STT",
  decide_follow_up: "Follow-up",
  rephrase_question: "Rephrase",
  synthesize_speech: "TTS",
}

function seconds(ms: number | undefined) {
  return ms === undefined ? "–" : `${(ms / 1000).toFixed(1)} s`
}

/** Timing of every live request, newest first, with a copy-as-JSON button. */
export function TimingTable({ rows }: { rows: TimingRow[] }) {
  const [copied, setCopied] = useState(false)
  if (rows.length === 0) return null

  const copy = async () => {
    await navigator.clipboard.writeText(JSON.stringify(rows, null, 2))
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  return (
    <div className="w-full max-w-3xl px-4 pb-10 sm:px-6">
      <div className="mb-2 flex items-center justify-between">
        <h2 className="text-sm font-medium">Timing</h2>
        <Button size="sm" variant="outline" onClick={copy}>
          <Copy />
          {copied ? "Copied" : "Copy results"}
        </Button>
      </div>
      <div className="overflow-x-auto rounded-lg border">
        <table className="w-full text-left text-xs tabular-nums">
          <thead className="bg-secondary text-muted-foreground">
            <tr>
              <th className="px-3 py-2 font-medium">Request</th>
              <th className="px-3 py-2 font-medium">Answer</th>
              <th className="px-3 py-2 font-medium">Steps (server)</th>
              <th className="px-3 py-2 font-medium">Server</th>
              <th className="px-3 py-2 font-medium">Waited</th>
              <th className="px-3 py-2 font-medium">Until next question</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {[...rows].reverse().map((row) => (
              <tr key={row.id} className="align-top">
                <td className="px-3 py-2 whitespace-nowrap">{row.label}</td>
                <td className="px-3 py-2">
                  {row.audioSeconds === undefined
                    ? "–"
                    : `${row.audioSeconds} s`}
                </td>
                <td className="px-3 py-2">
                  <div className="flex flex-col gap-0.5">
                    {row.steps.map((step) => (
                      <span
                        key={step.step}
                        className={cn(!step.ok && "text-destructive")}
                      >
                        {stepNames[step.step] ?? step.step}
                        {row.ttsProvider ? ` (${row.ttsProvider})` : ""}{" "}
                        {seconds(step.ms)}
                        {step.error ? ` · ${step.error}` : ""}
                      </span>
                    ))}
                    {row.note && (
                      <span className="max-w-xs text-muted-foreground">
                        {row.note}
                      </span>
                    )}
                  </div>
                </td>
                <td className="px-3 py-2">{seconds(row.serverMs)}</td>
                <td className="px-3 py-2 font-medium">{seconds(row.waitMs)}</td>
                <td className="px-3 py-2 font-medium">
                  {seconds(row.untilNextQuestionMs)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
