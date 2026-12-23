import { useMutation } from "@tanstack/react-query"
import { useId, useRef, useState } from "react"

import { type SessionDetail, SessionsService } from "@/client"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { useSessionErrors } from "./useSessionErrors"

type EditableCriterion = {
  key: string
  name: string
  description: string
  weight: string
}

export function SessionCriteria({
  session,
  canWrite,
  onSaved,
}: {
  session: SessionDetail
  canWrite: boolean
  onSaved: (session: SessionDetail) => void
}) {
  const keyPrefix = useId()
  const nextKey = useRef(0)
  function newKey() {
    const key = `${keyPrefix}-${nextKey.current}`
    nextKey.current += 1
    return key
  }
  const [items, setItems] = useState<EditableCriterion[]>(() =>
    session.criteria.map((item) => ({
      key: item.id,
      name: item.name,
      description: item.description ?? "",
      weight: String(item.weight_percent),
    })),
  )
  const { errors, clearErrors, onError } = useSessionErrors(session.id)
  const [saved, setSaved] = useState(false)
  const [confirmSuggestions, setConfirmSuggestions] = useState(false)
  const save = useMutation({
    mutationFn: () =>
      SessionsService.setSessionCriteria({
        path: { session_id: session.id },
        body: {
          items: items.map((item) => ({
            name: item.name.trim(),
            description: item.description.trim() || null,
            weight_percent: item.weight,
          })),
        },
      }),
    onError,
    onSuccess: ({ data }) => {
      onSaved(data)
      setSaved(true)
    },
  })
  const suggest = useMutation({
    mutationFn: () =>
      SessionsService.suggestSessionCriteria({
        path: { session_id: session.id },
        query: { source: "questions" },
      }),
    onError,
    onSuccess: ({ data }) => {
      setItems(
        data.items.map((item) => ({
          key: newKey(),
          name: item.name,
          description: item.description ?? "",
          weight: String(item.weight_percent),
        })),
      )
      setSaved(false)
      setConfirmSuggestions(false)
    },
  })
  const pending = save.isPending || suggest.isPending
  const total =
    items.reduce(
      (sum, item) => sum + Math.round(Number(item.weight || 0) * 100),
      0,
    ) / 100
  function edit(key: string, values: Partial<EditableCriterion>) {
    setItems(
      items.map((item) => (item.key === key ? { ...item, ...values } : item)),
    )
    setSaved(false)
    setConfirmSuggestions(false)
  }
  function generate() {
    clearErrors()
    suggest.mutate()
  }
  return (
    <section
      className="grid min-w-0 gap-4 rounded-xl border p-4"
      aria-label="Session criteria"
    >
      <h2 className="text-lg font-semibold">Evaluation criteria</h2>
      <p className="text-sm text-muted-foreground">
        Save your questions first, then suggest criteria from their skills. You
        can adjust each criterion and its weight.
      </p>
      {canWrite && (
        <div className="grid gap-3">
          <Button
            variant="outline"
            className="justify-self-start"
            disabled={pending}
            onClick={() =>
              items.length ? setConfirmSuggestions(true) : generate()
            }
          >
            {suggest.isPending ? "Loading..." : "Suggest from saved questions"}
          </Button>
          {confirmSuggestions && (
            <fieldset
              className="grid gap-2 rounded-md border p-3"
              aria-label="Replace criteria confirmation"
            >
              <p>
                Replace the criteria shown here with suggestions? Your changes
                will be replaced. Save criteria to keep the new suggestions.
              </p>
              <div className="flex flex-wrap gap-2">
                <Button
                  variant="outline"
                  disabled={pending}
                  onClick={() => setConfirmSuggestions(false)}
                >
                  Keep current criteria
                </Button>
                <Button disabled={pending} onClick={generate}>
                  Replace with suggestions
                </Button>
              </div>
            </fieldset>
          )}
        </div>
      )}
      <form
        className="grid min-w-0 gap-4"
        onSubmit={(event) => {
          event.preventDefault()
          if (canWrite && !pending) {
            clearErrors()
            setSaved(false)
            save.mutate()
          }
        }}
      >
        {items.map((item, index) => (
          <fieldset
            key={item.key}
            disabled={!canWrite || pending}
            className="grid min-w-0 gap-3 rounded-md border p-3"
          >
            <legend className="px-1 text-sm font-medium">
              Criterion {index + 1}
            </legend>
            <label
              className="grid gap-2"
              htmlFor={`criterion-name-${item.key}`}
            >
              Name
              <Input
                id={`criterion-name-${item.key}`}
                required
                maxLength={100}
                value={item.name}
                onChange={(event) =>
                  edit(item.key, { name: event.target.value })
                }
              />
            </label>
            <label
              className="grid gap-2"
              htmlFor={`criterion-description-${item.key}`}
            >
              Description
              <textarea
                id={`criterion-description-${item.key}`}
                className="min-h-20 w-full min-w-0 rounded-md border bg-background p-2 text-sm"
                value={item.description}
                onChange={(event) =>
                  edit(item.key, { description: event.target.value })
                }
              />
            </label>
            <label
              className="grid gap-2"
              htmlFor={`criterion-weight-${item.key}`}
            >
              Weight (%)
              <Input
                id={`criterion-weight-${item.key}`}
                type="number"
                required
                min={0.01}
                max={100}
                step={0.01}
                value={item.weight}
                onChange={(event) =>
                  edit(item.key, { weight: event.target.value })
                }
              />
            </label>
            {canWrite && (
              <Button
                type="button"
                variant="outline"
                className="justify-self-start"
                aria-label={`Remove criterion ${index + 1}`}
                onClick={() => {
                  setItems(items.filter((other) => other.key !== item.key))
                  setSaved(false)
                }}
              >
                Remove criterion
              </Button>
            )}
          </fieldset>
        ))}
        {items.length === 0 && (
          <p className="text-sm text-muted-foreground">No criteria yet.</p>
        )}
        <output aria-label="Weight total" className="font-medium">
          Total weight: {Number.isFinite(total) ? total.toFixed(2) : "—"}%
        </output>
        {canWrite && total !== 100 && (
          <p className="text-sm text-amber-700 dark:text-amber-400">
            {session.status === "draft"
              ? "Draft criteria can be saved now. Total weight must reach 100% before opening the session."
              : "Total weight must be 100% to save an open session."}
          </p>
        )}
        {errors}
        {saved && <p role="status">Criteria saved.</p>}
        {canWrite && (
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="outline"
              disabled={pending}
              onClick={() => {
                setItems([
                  ...items,
                  {
                    key: newKey(),
                    name: "",
                    description: "",
                    weight: "100",
                  },
                ])
                setSaved(false)
              }}
            >
              Add criterion
            </Button>
            <Button type="submit" disabled={pending}>
              {save.isPending ? "Saving..." : "Save criteria"}
            </Button>
          </div>
        )}
      </form>
    </section>
  )
}
