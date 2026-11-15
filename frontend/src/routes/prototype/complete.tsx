import { createFileRoute } from "@tanstack/react-router"
import { Check } from "lucide-react"

import { Screen, Title } from "@/components/Prototype/parts"

export const Route = createFileRoute("/prototype/complete")({
  component: Complete,
})

function Complete() {
  return (
    <Screen className="items-center text-center">
      <div>
        <div className="aoi-pop grid size-12 place-items-center rounded-full bg-primary text-primary-foreground [animation-delay:150ms]">
          <Check className="size-6" />
        </div>
      </div>
      <div className="flex flex-col gap-2">
        <Title>Interview complete</Title>
        <p className="text-sm text-muted-foreground">You can close this tab.</p>
      </div>
    </Screen>
  )
}
