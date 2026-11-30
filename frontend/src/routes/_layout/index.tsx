import { createFileRoute } from "@tanstack/react-router"

import useAuth from "@/hooks/useAuth"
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
  const { user: currentUser } = useAuth()

  return (
    <div>
      <div>
        {currentUser && (
          <p className="text-sm text-muted-foreground">
            {roleLabels[currentUser.role]} console
          </p>
        )}
        <h1 className="text-2xl truncate max-w-sm">
          Hi, {currentUser?.full_name || currentUser?.email} 👋
        </h1>
        <p className="text-muted-foreground">
          Welcome back, nice to see you again!!!
        </p>
      </div>
    </div>
  )
}
