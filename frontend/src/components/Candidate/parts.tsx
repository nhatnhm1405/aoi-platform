import type { LucideIcon } from "lucide-react"
import type { ReactNode } from "react"

import { Logo } from "@/components/Common/Logo"
import { cn } from "@/lib/utils"

export function CandidateLayout({
  children,
  wide = false,
}: {
  children: ReactNode
  wide?: boolean
}) {
  return (
    <div className="aoi-candidate flex min-h-dvh flex-col bg-background text-foreground antialiased">
      {/* The interview room has its own header, with the timer. */}
      {!wide && (
        <header className="flex h-14 shrink-0 items-center px-4 sm:px-6">
          <Logo className="h-7" asLink={false} />
        </header>
      )}
      <main
        className={cn(
          "flex flex-1",
          wide ? "flex-col" : "items-center justify-center px-4 pb-24 sm:px-6",
        )}
      >
        <div
          className={cn(
            "flex w-full min-w-0 flex-col",
            wide ? "flex-1" : "max-w-sm gap-8",
          )}
        >
          {children}
        </div>
      </main>
    </div>
  )
}

export function Title({ children }: { children: ReactNode }) {
  return <h1 className="text-2xl font-semibold tracking-tight">{children}</h1>
}

export function InfoList({
  rows,
}: {
  rows: { label: string; value: ReactNode }[]
}) {
  return (
    <dl className="divide-y rounded-lg border">
      {rows.map((row) => (
        <div
          key={row.label}
          className="flex items-start justify-between gap-4 px-4 py-3 text-sm"
        >
          <dt className="shrink-0 text-muted-foreground">{row.label}</dt>
          <dd className="min-w-0 text-right font-medium break-words">
            {row.value}
          </dd>
        </div>
      ))}
    </dl>
  )
}

export function StatusMessage({
  icon: Icon,
  title,
  children,
  action,
}: {
  icon: LucideIcon
  title: string
  children: ReactNode
  action?: ReactNode
}) {
  return (
    <div className="flex flex-col items-center gap-6 text-center">
      <div className="grid size-12 place-items-center rounded-full bg-secondary">
        <Icon className="size-5 text-muted-foreground" />
      </div>
      <div className="flex flex-col gap-2">
        <Title>{title}</Title>
        <div className="text-sm text-muted-foreground">{children}</div>
      </div>
      {action}
    </div>
  )
}
