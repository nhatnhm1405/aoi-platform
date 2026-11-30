import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useNavigate } from "@tanstack/react-router"
import { useState } from "react"

import { SessionsService } from "@/client"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { handleError } from "@/utils"
import {
  SessionSettingsFields,
  settingsBody,
  settingsValues,
} from "./SessionSettings"

export function CreateSession({
  candidateId,
  candidateName,
  onClose,
  onCreated,
}: {
  candidateId: string
  candidateName: string
  onClose: () => void
  onCreated: () => void
}) {
  const cache = useQueryClient()
  const navigate = useNavigate()
  const [values, setValues] = useState(settingsValues)
  const [error, setError] = useState("")
  const mutation = useMutation({
    mutationFn: () =>
      SessionsService.createSession({
        body: { candidate_id: candidateId, ...settingsBody(values) },
      }),
    onError: handleError.bind(setError),
    onSuccess: async ({ data }) => {
      cache.setQueryData(["sessions", "detail", data.id], data)
      await cache.invalidateQueries({ queryKey: ["candidates"] })
      onCreated()
      await navigate({
        to: "/sessions/$sessionId",
        params: { sessionId: data.id },
      })
    },
  })
  return (
    <Dialog
      open
      onOpenChange={(open) => !open && !mutation.isPending && onClose()}
    >
      <DialogContent className="max-h-[85dvh] min-w-0 overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Create interview session</DialogTitle>
          <DialogDescription className="[overflow-wrap:anywhere]">
            Create a draft for {candidateName}, then choose questions and
            criteria.
          </DialogDescription>
        </DialogHeader>
        <form
          className="grid min-w-0 gap-4"
          onSubmit={(event) => {
            event.preventDefault()
            if (!mutation.isPending) {
              setError("")
              mutation.mutate()
            }
          }}
        >
          <SessionSettingsFields
            values={values}
            onChange={setValues}
            disabled={mutation.isPending}
          />
          {error && (
            <p role="alert" className="text-destructive">
              {error}
            </p>
          )}
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              disabled={mutation.isPending}
              onClick={onClose}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? "Creating..." : "Create draft"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
