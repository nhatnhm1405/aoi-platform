import { useMutation } from "@tanstack/react-query"
import { useState } from "react"

import { type SessionDetail, SessionsService } from "@/client"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { handleError } from "@/utils"

export type SettingsValues = {
  question_count: string
  duration_minutes: string
  available_from: string
  available_until: string
  require_camera: boolean
}

function localTime(value: string | null) {
  if (!value) return ""
  const date = new Date(value)
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000)
    .toISOString()
    .slice(0, 16)
}

export function settingsValues(session?: SessionDetail): SettingsValues {
  return {
    question_count: String(session?.question_count ?? 1),
    duration_minutes: String(session?.duration_minutes ?? 30),
    available_from: localTime(session?.available_from ?? null),
    available_until: localTime(session?.available_until ?? null),
    require_camera: session?.require_camera ?? false,
  }
}

export function settingsBody(values: SettingsValues) {
  return {
    question_count: Number(values.question_count),
    duration_minutes: Number(values.duration_minutes),
    available_from: values.available_from
      ? new Date(values.available_from).toISOString()
      : null,
    available_until: values.available_until
      ? new Date(values.available_until).toISOString()
      : null,
    require_camera: values.require_camera,
  }
}

export function SessionSettingsFields({
  values,
  onChange,
  disabled,
}: {
  values: SettingsValues
  onChange: (values: SettingsValues) => void
  disabled: boolean
}) {
  return (
    <fieldset disabled={disabled} className="grid min-w-0 gap-4 sm:grid-cols-2">
      <label className="grid gap-2" htmlFor="session-question-count">
        Number of questions
        <Input
          id="session-question-count"
          type="number"
          min={1}
          step={1}
          required
          value={values.question_count}
          onChange={(event) =>
            onChange({ ...values, question_count: event.target.value })
          }
        />
      </label>
      <label className="grid gap-2" htmlFor="session-duration">
        Duration (minutes)
        <Input
          id="session-duration"
          type="number"
          min={1}
          step={1}
          required
          value={values.duration_minutes}
          onChange={(event) =>
            onChange({ ...values, duration_minutes: event.target.value })
          }
        />
      </label>
      <label className="grid min-w-0 gap-2" htmlFor="session-from">
        Available from
        <Input
          id="session-from"
          type="datetime-local"
          value={values.available_from}
          onChange={(event) =>
            onChange({ ...values, available_from: event.target.value })
          }
        />
      </label>
      <label className="grid min-w-0 gap-2" htmlFor="session-until">
        Available until
        <Input
          id="session-until"
          type="datetime-local"
          value={values.available_until}
          onChange={(event) =>
            onChange({ ...values, available_until: event.target.value })
          }
        />
      </label>
      <label className="flex items-center gap-2 sm:col-span-2">
        <input
          type="checkbox"
          checked={values.require_camera}
          onChange={(event) =>
            onChange({ ...values, require_camera: event.target.checked })
          }
        />
        Require camera check
      </label>
      <p className="text-sm text-muted-foreground sm:col-span-2">
        Times use your device&apos;s time zone. Leave them blank for no time
        limit on starting. Once started, the candidate gets the full duration.
      </p>
    </fieldset>
  )
}

export function SessionSettings({
  session,
  canWrite,
  onSaved,
}: {
  session: SessionDetail
  canWrite: boolean
  onSaved: (session: SessionDetail) => void
}) {
  const [values, setValues] = useState(() => settingsValues(session))
  const [error, setError] = useState("")
  const [saved, setSaved] = useState(false)
  const mutation = useMutation({
    mutationFn: () =>
      SessionsService.updateSession({
        path: { session_id: session.id },
        body: settingsBody(values),
      }),
    onError: handleError.bind(setError),
    onSuccess: ({ data }) => {
      onSaved(data)
      setSaved(true)
    },
  })
  return (
    <section
      className="grid min-w-0 gap-4 rounded-xl border p-4"
      aria-label="Session settings"
    >
      <h2 className="text-lg font-semibold">Settings</h2>
      <form
        className="grid min-w-0 gap-4"
        onSubmit={(event) => {
          event.preventDefault()
          if (canWrite && !mutation.isPending) {
            setError("")
            setSaved(false)
            mutation.mutate()
          }
        }}
      >
        <SessionSettingsFields
          values={values}
          disabled={!canWrite || mutation.isPending}
          onChange={(next) => {
            setValues(next)
            setSaved(false)
          }}
        />
        {error && (
          <p role="alert" className="text-destructive">
            {error}
          </p>
        )}
        {saved && <p role="status">Settings saved.</p>}
        {canWrite && (
          <Button
            type="submit"
            className="justify-self-start"
            disabled={mutation.isPending}
          >
            {mutation.isPending ? "Saving..." : "Save settings"}
          </Button>
        )}
      </form>
    </section>
  )
}
