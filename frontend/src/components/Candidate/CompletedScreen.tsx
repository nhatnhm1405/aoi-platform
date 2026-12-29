import { LivingIcon } from "@/components/Interview/LivingIcon"
import { cn } from "@/lib/utils"

export function CompletedMessage({ className }: { className?: string }) {
  return (
    <h1
      className={cn(
        "text-center text-[1.75rem] leading-snug font-medium tracking-tight sm:text-[2.5rem]",
        className,
      )}
    >
      Thank you. <br />
      You can close this tab.
    </h1>
  )
}

/** Shown when a finished interview is opened again. */
export function CompletedScreen() {
  return (
    <div className="flex flex-col items-center gap-9">
      <LivingIcon shape="done" />
      <CompletedMessage />
    </div>
  )
}
