import type { ReactNode } from "react"

import { cn } from "@/lib/utils"

export function Screen({
  children,
  className,
}: {
  children: ReactNode
  className?: string
}) {
  return (
    <div className="flex flex-1 items-center justify-center px-4 pb-24 sm:px-6">
      <div
        className={cn(
          "aoi-stagger flex w-full max-w-sm flex-col gap-8",
          className,
        )}
      >
        {children}
      </div>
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
          className="flex items-center justify-between gap-4 px-4 py-3 text-sm"
        >
          <dt className="text-muted-foreground">{row.label}</dt>
          <dd className="text-right font-medium">{row.value}</dd>
        </div>
      ))}
    </dl>
  )
}
