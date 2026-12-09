import { CircleCheck } from "lucide-react"

import { StatusMessage } from "@/components/Candidate/parts"

export function CompletedScreen() {
  return (
    <StatusMessage icon={CircleCheck} title="Interview completed">
      <p>Your interview has ended. Thank you for your time.</p>
      <p>You can close this tab.</p>
    </StatusMessage>
  )
}
