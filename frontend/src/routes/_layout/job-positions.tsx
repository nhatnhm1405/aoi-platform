import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import axios from "axios"
import { useState } from "react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import useAuth from "@/hooks/useAuth"

type Position = {
  id: string
  title: string
  description: string | null
  level: string | null
  status: "open" | "closed"
  candidate_count: number
}
type Form = {
  title: string
  description: string
  level: string
  status: "open" | "closed"
}
const empty: Form = { title: "", description: "", level: "", status: "open" }
const api = axios.create({ baseURL: import.meta.env.VITE_API_URL ?? "" })
api.interceptors.request.use((config) => {
  config.headers.Authorization = `Bearer ${localStorage.getItem("access_token") ?? ""}`
  return config
})

export const Route = createFileRoute("/_layout/job-positions")({
  component: JobPositions,
})

function JobPositions() {
  const { user } = useAuth()
  const cache = useQueryClient()
  const [search, setSearch] = useState("")
  const [status, setStatus] = useState("")
  const [page, setPage] = useState(0)
  const [editing, setEditing] = useState<Position | null>(null)
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState<Form>(empty)
  const [error, setError] = useState("")
  const query = useQuery({
    queryKey: ["job-positions", search, status, page],
    queryFn: async () =>
      (
        await api.get<{ data: Position[]; count: number }>(
          "/api/v1/job-positions/",
          {
            params: {
              skip: page * 50,
              limit: 50,
              q: search || undefined,
              status: status || undefined,
            },
          },
        )
      ).data,
  })
  const refresh = () => cache.invalidateQueries({ queryKey: ["job-positions"] })
  const mutation = useMutation({
    mutationFn: async ({
      action,
      position,
    }: {
      action: "save" | "delete"
      position?: Position
    }) => {
      if (action === "delete" && position)
        return api.delete(`/api/v1/job-positions/${position.id}`)
      const body = {
        title: form.title.trim(),
        description: form.description || null,
        level: form.level || null,
      }
      return editing
        ? api.patch(`/api/v1/job-positions/${editing.id}`, {
            ...body,
            status: form.status,
          })
        : api.post("/api/v1/job-positions/", body)
    },
    onSuccess: async () => {
      setShowForm(false)
      setEditing(null)
      setError("")
      await refresh()
    },
    onError: (e) => {
      if (axios.isAxiosError(e))
        setError(e.response?.data?.detail?.message ?? "Unable to save changes")
      else setError("Unable to save changes")
    },
  })
  const edit = (position: Position | null) => {
    setEditing(position)
    setForm(
      position
        ? {
            title: position.title,
            description: position.description ?? "",
            level: position.level ?? "",
            status: position.status,
          }
        : empty,
    )
    setError("")
    setShowForm(true)
  }
  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Job Positions</h1>
        {user?.role === "hr" && (
          <Button onClick={() => edit(null)}>Add position</Button>
        )}
      </div>
      <div className="flex gap-3">
        <Input
          aria-label="Search positions"
          placeholder="Search positions"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value)
            setPage(0)
          }}
        />
        <select
          aria-label="Status"
          className="rounded-md border bg-background px-3"
          value={status}
          onChange={(e) => {
            setStatus(e.target.value)
            setPage(0)
          }}
        >
          <option value="">All statuses</option>
          <option value="open">Open</option>
          <option value="closed">Closed</option>
        </select>
      </div>
      {error && (
        <p role="alert" className="text-destructive">
          {error}
        </p>
      )}
      {query.isLoading && <p>Loading positions...</p>}
      {query.isError && <p role="alert">Unable to load positions.</p>}
      {query.data?.data.map((position) => (
        <div
          key={position.id}
          data-testid="position-card"
          className="min-w-0 rounded-lg border p-4"
        >
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="min-w-0 flex-1 basis-48">
              <h2 className="wrap-anywhere font-semibold">{position.title}</h2>
              <p className="text-sm text-muted-foreground">
                {position.level || "No level"} · {position.status}
              </p>
              <p className="mt-1 text-sm text-muted-foreground">
                {position.candidate_count.toLocaleString()}{" "}
                {position.candidate_count === 1 ? "candidate" : "candidates"}
              </p>
            </div>
            {user?.role === "hr" && (
              <div className="flex gap-2">
                <Button variant="outline" onClick={() => edit(position)}>
                  Edit
                </Button>
                <Button
                  variant="outline"
                  disabled={mutation.isPending}
                  onClick={() => {
                    if (window.confirm(`Delete ${position.title}?`))
                      mutation.mutate({ action: "delete", position })
                  }}
                >
                  Delete
                </Button>
              </div>
            )}
          </div>
          {position.description && (
            <p className="mt-3 whitespace-pre-wrap wrap-anywhere text-sm">
              {position.description}
            </p>
          )}
        </div>
      ))}
      {query.data && query.data.count === 0 && <p>No positions found.</p>}
      {query.data && query.data.count > 50 && (
        <div className="flex items-center gap-3">
          <Button
            variant="outline"
            disabled={page === 0}
            onClick={() => setPage(page - 1)}
          >
            Previous
          </Button>
          <span>Page {page + 1}</span>
          <Button
            variant="outline"
            disabled={(page + 1) * 50 >= query.data.count}
            onClick={() => setPage(page + 1)}
          >
            Next
          </Button>
        </div>
      )}
      {showForm && (
        <form
          className="grid gap-4 rounded-lg border p-4"
          onSubmit={(event) => {
            event.preventDefault()
            mutation.mutate({ action: "save" })
          }}
        >
          <h2 className="font-semibold">
            {editing ? "Edit position" : "Add position"}
          </h2>
          <label htmlFor="position-title">
            Title
            <Input
              id="position-title"
              required
              maxLength={200}
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
            />
          </label>
          <label htmlFor="position-level">
            Level
            <Input
              id="position-level"
              maxLength={50}
              value={form.level}
              onChange={(e) => setForm({ ...form, level: e.target.value })}
            />
          </label>
          <label>
            Description
            <textarea
              className="min-h-32 w-full rounded-md border bg-background p-2"
              value={form.description}
              onChange={(e) =>
                setForm({ ...form, description: e.target.value })
              }
            />
          </label>
          {editing && (
            <label>
              Status{" "}
              <select
                className="rounded-md border bg-background p-2"
                value={form.status}
                onChange={(e) =>
                  setForm({ ...form, status: e.target.value as Form["status"] })
                }
              >
                <option value="open">Open</option>
                <option value="closed">Closed</option>
              </select>
            </label>
          )}
          <div className="flex gap-2">
            <Button
              type="submit"
              disabled={mutation.isPending || !form.title.trim()}
            >
              Save
            </Button>
            <Button
              type="button"
              variant="outline"
              onClick={() => setShowForm(false)}
            >
              Cancel
            </Button>
          </div>
        </form>
      )}
    </div>
  )
}
