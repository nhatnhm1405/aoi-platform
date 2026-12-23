import { queryOptions } from "@tanstack/react-query"
import { redirect } from "@tanstack/react-router"

import { AuthService, type CurrentUserPublic } from "@/client"

export type Role = CurrentUserPublic["role"]

export const roleLabels: Record<Role, string> = { admin: "Admin", hr: "HR" }

export const isLoggedIn = () => {
  return localStorage.getItem("access_token") !== null
}

export const currentUserQueryOptions = queryOptions({
  queryKey: ["currentUser"],
  queryFn: async () => (await AuthService.readMe()).data,
  // Route guards read this on every navigation
  staleTime: 30_000,
})

/**
 * Route guard: other roles go back to the dashboard. This only shapes the
 * console; the backend checks the role on every request.
 */
export const requireRole = (user: CurrentUserPublic, ...roles: Role[]) => {
  if (!roles.includes(user.role)) {
    throw redirect({ to: "/" })
  }
}
