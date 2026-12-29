import { CircleCheck } from "lucide-react"

import { StatusMessage } from "@/components/Candidate/parts"

export function CompletedScreen() {
  return (
    <StatusMessage icon={CircleCheck} title="Interview completed">
      Thank you. You can close this tab.
    </StatusMessage>
  )
}
