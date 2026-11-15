import { createFileRoute, Link } from "@tanstack/react-router"
import { Clock, LinkIcon } from "lucide-react"

import { getTokenStatus, session } from "@/components/Prototype/mock"
import { InfoList, Screen, Title } from "@/components/Prototype/parts"
import { Button } from "@/components/ui/button"

export const Route = createFileRoute("/prototype/join/$token")({
  component: Join,
})

function Join() {
  const { token } = Route.useParams()
  const status = getTokenStatus(token)

  if (status !== "valid") {
    const Icon = status === "expired" ? Clock : LinkIcon
    return (
      <Screen className="items-center text-center">
        <div className="grid size-12 place-items-center rounded-full bg-secondary">
          <Icon className="size-5 text-muted-foreground" />
        </div>
        <div className="flex flex-col gap-2">
          <Title>
            {status === "expired" ? "Link expired" : "Invalid link"}
          </Title>
          <p className="text-sm text-muted-foreground">
            Contact HR for a new link.
          </p>
        </div>
      </Screen>
    )
  }

  return (
    <Screen>
      <div className="flex flex-col gap-1">
        <Title>{session.position}</Title>
        <p className="text-sm text-muted-foreground">{session.company}</p>
      </div>
      <InfoList
        rows={[
          { label: "Duration", value: `${session.durationMin} min` },
          { label: "Questions", value: session.questionCount },
          { label: "Available until", value: session.availableUntil },
        ]}
      />
      <Button size="lg" asChild>
        <Link to="/prototype/confirm">Continue</Link>
      </Button>
    </Screen>
  )
}
