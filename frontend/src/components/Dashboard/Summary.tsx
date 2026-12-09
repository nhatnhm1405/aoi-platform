import { Link } from "@tanstack/react-router"
import {
  ArrowUpRight,
  BriefcaseBusiness,
  ClipboardList,
  Users,
} from "lucide-react"

import type { DashboardSummary } from "@/client"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"

const number = (value: number) => value.toLocaleString()

function Counts({ items }: { items: { label: string; count: number }[] }) {
  return (
    <dl className="grid gap-3">
      {items.map(({ label, count }) => (
        <div
          key={label}
          className="flex items-center justify-between gap-4 text-sm"
        >
          <dt className="text-muted-foreground">{label}</dt>
          <dd className="font-medium tabular-nums">{number(count)}</dd>
        </div>
      ))}
    </dl>
  )
}

export function Summary({ summary }: { summary: DashboardSummary }) {
  const groups = [
    {
      title: "Job positions",
      icon: BriefcaseBusiness,
      to: "/job-positions" as const,
      items: [
        { label: "Open", count: summary.job_positions.open },
        { label: "Closed", count: summary.job_positions.closed },
      ],
    },
    {
      title: "Candidates",
      icon: Users,
      to: "/candidates" as const,
      items: [
        { label: "New", count: summary.candidates.new },
        { label: "Interviewing", count: summary.candidates.interviewing },
        {
          label: "Awaiting decision",
          count: summary.candidates.awaiting_decision,
        },
        { label: "Passed", count: summary.candidates.passed },
        { label: "Failed", count: summary.candidates.failed },
      ],
    },
    {
      title: "Interview sessions",
      icon: ClipboardList,
      to: "/sessions" as const,
      items: [
        { label: "Draft", count: summary.sessions.draft },
        { label: "Open", count: summary.sessions.open },
        { label: "In progress", count: summary.sessions.in_progress },
        { label: "Completed", count: summary.sessions.completed },
        { label: "Cancelled", count: summary.sessions.cancelled },
        { label: "Expired", count: summary.sessions.expired },
      ],
    },
  ]

  return (
    <div className="grid items-start gap-4 md:grid-cols-3">
      {groups.map(({ title, icon: Icon, to, items }) => (
        <Card
          key={title}
          className="min-w-0"
          data-testid={`summary-${to.slice(1)}`}
        >
          <CardHeader>
            <CardTitle>
              <Link
                to={to}
                aria-label={`View ${title.toLowerCase()}`}
                className="flex items-center justify-between gap-3 text-sm"
              >
                <span className="flex items-center gap-2">
                  <Icon
                    className="size-4 text-muted-foreground"
                    aria-hidden="true"
                  />
                  {title}
                </span>
                <ArrowUpRight
                  className="size-4 text-muted-foreground"
                  aria-hidden="true"
                />
              </Link>
            </CardTitle>
            <p
              className="text-4xl font-semibold tracking-tight tabular-nums"
              data-testid="total"
            >
              {number(items.reduce((total, item) => total + item.count, 0))}
            </p>
          </CardHeader>
          <CardContent>
            <Counts items={items} />
          </CardContent>
        </Card>
      ))}
    </div>
  )
}

export function ResultsChart({
  decisions,
}: {
  decisions: DashboardSummary["decisions"]
}) {
  const items = [
    { label: "Pending", count: decisions.pending, color: "bg-amber-500" },
    { label: "Pass", count: decisions.pass, color: "bg-emerald-500" },
    { label: "Fail", count: decisions.fail, color: "bg-rose-500" },
  ]
  const total = items.reduce((sum, item) => sum + item.count, 0)
  const maximum = Math.max(1, ...items.map((item) => item.count))

  return (
    <Card>
      <CardHeader>
        <CardTitle>Interview results</CardTitle>
        <p className="text-sm text-muted-foreground">
          HR decisions across completed sessions. A candidate may have more than
          one session.
        </p>
      </CardHeader>
      <CardContent>
        <figure aria-label="Interview results" className="grid gap-5">
          <figcaption className="text-sm text-muted-foreground">
            {total === 0
              ? "No completed sessions yet."
              : `${number(total)} completed sessions`}
          </figcaption>
          <dl className="grid gap-5">
            {items.map(({ label, count, color }) => (
              <div
                key={label}
                className="grid grid-cols-[4.5rem_minmax(0,1fr)_auto] items-center gap-3"
              >
                <dt className="text-sm">{label}</dt>
                <dd className="col-span-2 grid grid-cols-subgrid items-center gap-3">
                  <div
                    aria-hidden="true"
                    className="h-3 overflow-hidden rounded-full bg-muted"
                  >
                    <div
                      className={`h-full rounded-full ${color}`}
                      style={{ width: `${(count / maximum) * 100}%` }}
                    />
                  </div>
                  <span className="text-sm font-medium tabular-nums">
                    {number(count)}
                  </span>
                </dd>
              </div>
            ))}
          </dl>
        </figure>
      </CardContent>
    </Card>
  )
}
