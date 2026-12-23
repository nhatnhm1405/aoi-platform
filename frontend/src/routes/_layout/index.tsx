import { useQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { RefreshCw } from "lucide-react"

import { DashboardService } from "@/client"
import { ResultsChart, Summary } from "@/components/Dashboard/Summary"
import { Button } from "@/components/ui/button"
import { roleLabels } from "@/lib/auth"

export const Route = createFileRoute("/_layout/")({
  component: Dashboard,
  head: () => ({
    meta: [
      {
        title: "Dashboard - AOI",
      },
    ],
  }),
})

function Dashboard() {
  const { currentUser } = Route.useRouteContext()
  const summary = useQuery({
    queryKey: ["dashboard", "summary"],
    queryFn: async () => (await DashboardService.getSummary()).data,
    retry: false,
  })

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-sm text-muted-foreground">
            {roleLabels[currentUser.role]} console
          </p>
          <h1 className="text-2xl font-bold tracking-tight">Dashboard</h1>
          <p className="text-muted-foreground">
            Welcome back, nice to see you again!
          </p>
        </div>
        <Button
          variant="outline"
          disabled={summary.isFetching}
          onClick={() => summary.refetch()}
        >
          <RefreshCw className="size-4" aria-hidden="true" />
          Refresh
        </Button>
      </div>
      {summary.isPending && <p role="status">Loading dashboard...</p>}
      {summary.isError && (
        <div
          role="alert"
          className="flex flex-wrap items-center gap-3 rounded-lg border p-4"
        >
          <p>Unable to load dashboard.</p>
          <Button
            variant="outline"
            disabled={summary.isFetching}
            onClick={() => summary.refetch()}
          >
            Try again
          </Button>
        </div>
      )}
      {summary.isSuccess && (
        <>
          <Summary summary={summary.data} />
          <ResultsChart decisions={summary.data.decisions} />
        </>
      )}
    </div>
  )
}
