import { useMutation } from "@tanstack/react-query"
import { ChevronDown, X } from "lucide-react"
import { useEffect, useId, useRef, useState } from "react"

import { SessionsService } from "@/client"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import type { PanelProps } from "./SessionSetup"
import { useSessionErrors } from "./useSessionErrors"

type EditableCriterion = {
  key: string
  name: string
  description: string
  weight: string
}

// Order is left out: criteria saved together may come back in another order.
function fingerprint(
  items: { name: string; description?: string | null; weight: string }[],
) {
  return JSON.stringify(
    items
      .map((item) => [
        item.name.trim(),
        item.description?.trim() ?? "",
        Number(item.weight),
      ])
      .sort(),
  )
}

export function SessionCriteria({
  session,
  canWrite,
  onSaved,
  onState,
}: PanelProps) {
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
  const [expanded, setExpanded] = useState<string>()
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
  const unsaved =
    fingerprint(items) !==
    fingerprint(
      session.criteria.map((item) => ({
        name: item.name,
        description: item.description,
        weight: String(item.weight_percent),
      })),
    )
  const missing = total === 100 ? "" : `${total}%`
  useEffect(
    () => onState("Criteria", { unsaved, missing }),
    [onState, unsaved, missing],
  )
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
    <section className="grid min-w-0 gap-4" aria-label="Session criteria">
      {canWrite && (
        <div className="grid gap-3">
          <p className="text-sm text-muted-foreground">
            Save your questions first, then suggest criteria.
          </p>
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
        {items.length > 0 && (
          <div className="min-w-0 divide-y rounded-xl border">
            {items.map((item, index) => {
              const open = expanded === item.key
              return (
                <fieldset
                  key={item.key}
                  aria-label={`Criterion ${index + 1}`}
                  className="flex min-w-0 flex-wrap items-center gap-2 p-3"
                >
                  <Input
                    aria-label="Name"
                    placeholder="Criterion name"
                    className="basis-full sm:flex-1 sm:basis-0"
                    required
                    maxLength={100}
                    disabled={!canWrite || pending}
                    value={item.name}
                    onChange={(event) =>
                      edit(item.key, { name: event.target.value })
                    }
                  />
                  <Input
                    aria-label="Weight (%)"
                    className="w-24"
                    type="number"
                    required
                    min={0.01}
                    max={100}
                    step={0.01}
                    disabled={!canWrite || pending}
                    value={item.weight}
                    onChange={(event) =>
                      edit(item.key, { weight: event.target.value })
                    }
                  />
                  <span
                    className="text-sm text-muted-foreground"
                    aria-hidden="true"
                  >
                    %
                  </span>
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    className="ml-auto"
                    aria-expanded={open}
                    aria-label={`Description of criterion ${index + 1}`}
                    onClick={() => setExpanded(open ? undefined : item.key)}
                  >
                    Description
                    <ChevronDown className={open ? "rotate-180" : undefined} />
                  </Button>
                  {canWrite && (
                    <Button
                      type="button"
                      size="icon"
                      variant="ghost"
                      className="size-8"
                      disabled={pending}
                      aria-label={`Remove criterion ${index + 1}`}
                      onClick={() => {
                        setItems(items.filter((other) => other !== item))
                        setSaved(false)
                      }}
                    >
                      <X />
                    </Button>
                  )}
                  {open && (
                    <textarea
                      aria-label="Description"
                      placeholder="What a good answer shows"
                      className="min-h-20 w-full min-w-0 rounded-md border bg-background p-2 text-sm"
                      disabled={!canWrite || pending}
                      value={item.description}
                      onChange={(event) =>
                        edit(item.key, { description: event.target.value })
                      }
                    />
                  )}
                </fieldset>
              )
            })}
          </div>
        )}
        {items.length === 0 && (
          <p className="text-sm text-muted-foreground">No criteria yet.</p>
        )}
        <output aria-label="Weight total" className="font-medium">
          Total weight: {Number.isFinite(total) ? total.toFixed(2) : "—"}%
        </output>
        {canWrite && total !== 100 && (
          <p className="text-sm text-amber-700 dark:text-amber-400">
            {session.status === "draft"
              ? "Total weight must reach 100% before opening the session."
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
                    // Whatever is left to reach 100%.
                    weight:
                      total < 100
                        ? String(Math.round((100 - total) * 100) / 100)
                        : "",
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
