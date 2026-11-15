import { createFileRoute, Link } from "@tanstack/react-router"

import { candidate, session } from "@/components/Prototype/mock"
import { InfoList, Screen, Title } from "@/components/Prototype/parts"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"

export const Route = createFileRoute("/prototype/confirm")({
  component: Confirm,
})

function Confirm() {
  return (
    <Screen>
      <Title>Confirm your details</Title>
      <InfoList
        rows={[
          { label: "Name", value: candidate.name },
          { label: "Email", value: candidate.email },
          { label: "Phone", value: candidate.phone },
          { label: "Position", value: session.position },
        ]}
      />
      <div className="flex flex-col gap-2">
        <Button size="lg" asChild>
          <Link to="/prototype/check">Confirm</Link>
        </Button>
        <Dialog>
          <DialogTrigger asChild>
            <Button size="lg" variant="ghost" className="text-muted-foreground">
              Something is wrong
            </Button>
          </DialogTrigger>
          <DialogContent className="sm:max-w-sm">
            <DialogHeader>
              <DialogTitle>Contact HR</DialogTitle>
              <DialogDescription>
                <a
                  href={`mailto:${session.hrEmail}`}
                  className="text-primary hover:underline"
                >
                  {session.hrEmail}
                </a>
              </DialogDescription>
            </DialogHeader>
          </DialogContent>
        </Dialog>
      </div>
    </Screen>
  )
}
