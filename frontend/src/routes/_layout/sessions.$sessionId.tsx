import { useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute, Link } from "@tanstack/react-router"
import axios from "axios"
import { QRCodeSVG } from "qrcode.react"
import { useCallback, useState } from "react"

import { type SessionDetail, SessionsService } from "@/client"
import { SessionResults } from "@/components/Sessions/SessionResults"
import {
  type PanelState,
  SessionSetup,
} from "@/components/Sessions/SessionSetup"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { requireRole } from "@/lib/auth"

export const Route = createFileRoute("/_layout/sessions/$sessionId")({
  component: SessionConfiguration,
  beforeLoad: ({ context }) => requireRole(context.currentUser, "admin", "hr"),
  head: () => ({ meta: [{ title: "Interview session - AOI" }] }),
})

function SessionConfiguration() {
  const [joinUrl, setJoinUrl] = useState("")
  const [linkError, setLinkError] = useState<string[]>([])
  const [confirmCancel, setConfirmCancel] = useState(false)
  const [pending, setPending] = useState(false)
  const [copied, setCopied] = useState(false)
  const [tab, setTab] = useState("Settings")
  const [states, setStates] = useState<Record<string, PanelState>>({})
  const onState = useCallback(
    (label: string, state: PanelState) =>
      setStates((current) => ({ ...current, [label]: state })),
    [],
  )
  const { currentUser } = Route.useRouteContext()
  const { sessionId } = Route.useParams()
  const cache = useQueryClient()
  const detail = useQuery({
    queryKey: ["sessions", "detail", sessionId],
    refetchInterval: (query) =>
      query.state.data?.evaluation_status === "processing" ? 3000 : false,
    queryFn: async () =>
      (await SessionsService.getSession({ path: { session_id: sessionId } }))
        .data,
  })
  function onSaved(session: SessionDetail) {
    setLinkError([])
    // A delayed save response must not re-enable editing after cancellation.
    cache.setQueryData<SessionDetail>(
      ["sessions", "detail", sessionId],
      (current) =>
        current && current.status !== "draft" && current.status !== "open"
          ? current
          : session,
    )
    void cache.invalidateQueries({ queryKey: ["candidates"] })
    void cache.invalidateQueries({ queryKey: ["sessions", "list"] })
    void cache.invalidateQueries({ queryKey: ["dashboard"] })
  }
  async function issueLink(reissue: boolean) {
    if (
      reissue &&
      !window.confirm("The previous link will stop working. Continue?")
    )
      return
    // Opening uses the saved session, so unsaved edits would be lost.
    const unsaved = Object.keys(states).find((label) => states[label].unsaved)
    if (!reissue && unsaved) {
      setTab(unsaved)
      setLinkError([`Save your changes in ${unsaved} before opening.`])
      return
    }
    setPending(true)
    setLinkError([])
    try {
      const request = { path: { session_id: sessionId } }
      const { data } = reissue
        ? await SessionsService.reissueLink(request)
        : await SessionsService.openSession(request)
      setJoinUrl(data.join_url)
      setCopied(false)
      onSaved(data.session)
    } catch (error) {
      const body = axios.isAxiosError(error)
        ? error.response?.data?.detail
        : undefined
      setLinkError(
        Array.isArray(body?.errors)
          ? body.errors
          : [body?.message ?? "Could not issue link."],
      )
      // The status may have changed elsewhere (opened, expired, cancelled).
      void detail.refetch()
    } finally {
      setPending(false)
    }
  }
  async function cancelSession() {
    setPending(true)
    setLinkError([])
    try {
      const { data } = await SessionsService.cancelSession({
        path: { session_id: sessionId },
      })
      setJoinUrl("")
      onSaved(data)
    } catch (error) {
      const body = axios.isAxiosError(error)
        ? error.response?.data?.detail
        : undefined
      setLinkError([body?.message ?? "Could not cancel session."])
      await detail.refetch()
    } finally {
      setConfirmCancel(false)
      setPending(false)
    }
  }
  const canWrite =
    currentUser.role === "hr" &&
    (detail.data?.status === "draft" || detail.data?.status === "open")
  const completed = detail.data?.status === "completed"
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <Link
        to={completed ? "/sessions" : "/candidates"}
        className="text-sm text-muted-foreground underline"
      >
        {completed ? "Back to sessions" : "Back to candidates"}
      </Link>
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-bold tracking-tight">
          {completed ? "Interview results" : "Interview session"}
        </h1>
        {detail.data && (
          <Badge variant="secondary">
            {detail.data.status.replace(/_/g, " ")}
          </Badge>
        )}
      </div>
      {detail.isPending && <p>Loading session...</p>}
      {detail.isError && (
        <p role="alert">
          Unable to load this session. It may be unavailable.{" "}
          <Button variant="link" onClick={() => detail.refetch()}>
            Retry session
          </Button>
        </p>
      )}
      {detail.data && (
        <>
          {linkError.length > 0 && (
            <div role="alert" className="text-destructive">
              {canWrite
                ? linkError.map((message) => <p key={message}>{message}</p>)
                : "This session can no longer be edited or cancelled."}
            </div>
          )}
          {canWrite && (
            <div className="grid gap-3">
              <div className="flex flex-wrap gap-2">
                <Button
                  className="w-fit"
                  disabled={pending}
                  onClick={() => issueLink(detail.data.status === "open")}
                >
                  {pending
                    ? "Please wait..."
                    : detail.data.status === "draft"
                      ? "Open session"
                      : "Reissue link"}
                </Button>
                <Dialog
                  open={confirmCancel}
                  onOpenChange={(open) => {
                    if (!pending) setConfirmCancel(open)
                  }}
                >
                  <DialogTrigger asChild>
                    <Button variant="destructive" disabled={pending}>
                      Cancel session
                    </Button>
                  </DialogTrigger>
                  <DialogContent role="alertdialog" showCloseButton={false}>
                    <DialogHeader>
                      <DialogTitle>Cancel interview session?</DialogTitle>
                      <DialogDescription>
                        The candidate will no longer be able to access this
                        session. This action cannot be undone.
                      </DialogDescription>
                    </DialogHeader>
                    <DialogFooter>
                      <DialogClose asChild>
                        <Button variant="outline" disabled={pending}>
                          Keep session
                        </Button>
                      </DialogClose>
                      <Button
                        variant="destructive"
                        disabled={pending}
                        onClick={cancelSession}
                      >
                        {pending ? "Cancelling..." : "Cancel session"}
                      </Button>
                    </DialogFooter>
                  </DialogContent>
                </Dialog>
              </div>
              {joinUrl && (
                <div className="grid min-w-0 gap-2">
                  <label htmlFor="join-url">Candidate link</label>
                  <input
                    id="join-url"
                    className="w-full rounded border p-2"
                    readOnly
                    value={joinUrl}
                    onFocus={(event) => event.currentTarget.select()}
                  />
                  <Button
                    className="w-fit"
                    variant="outline"
                    onClick={async () => {
                      try {
                        await navigator.clipboard.writeText(joinUrl)
                        setCopied(true)
                      } catch {
                        setLinkError(["Select the link and copy it manually."])
                      }
                    }}
                  >
                    {copied ? "Copied" : "Copy link"}
                  </Button>
                  <QRCodeSVG
                    className="rounded border"
                    value={joinUrl}
                    title="QR code for the candidate link"
                    size={200}
                    marginSize={4}
                  />
                </div>
              )}
            </div>
          )}
          <div className="grid gap-1 [overflow-wrap:anywhere]">
            <p className="font-medium">{detail.data.candidate.full_name}</p>
            <p className="text-sm text-muted-foreground">
              {detail.data.candidate.email} · {detail.data.job_position.title}
            </p>
            {!canWrite && !completed && (
              <p className="text-sm text-muted-foreground">
                Read-only session configuration.
              </p>
            )}
          </div>
          <SessionResults
            key={sessionId}
            session={detail.data}
            isHR={currentUser.role === "hr"}
          >
            <SessionSetup
              key={`${sessionId}-${detail.data.status}`}
              session={detail.data}
              canWrite={canWrite}
              onSaved={onSaved}
              onState={onState}
              tab={tab}
              onTab={setTab}
              states={states}
            />
          </SessionResults>
        </>
      )}
    </div>
  )
}
