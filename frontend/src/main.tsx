import {
  MutationCache,
  QueryCache,
  QueryClient,
  QueryClientProvider,
} from "@tanstack/react-query"
import { createRouter, RouterProvider } from "@tanstack/react-router"
import { AxiosError } from "axios"
import { StrictMode } from "react"
import ReactDOM from "react-dom/client"
import { client } from "./client/client.gen"
import { ThemeProvider } from "./components/theme-provider"
import { Toaster } from "./components/ui/sonner"
import "./index.css"
import { routeTree } from "./routeTree.gen"

client.setConfig({
  baseURL: import.meta.env.VITE_API_URL ?? "",
  // Only the staff JWT comes from storage. The candidate link token is sent
  // per request, so the JWT never fills the `X-Session-Token` header.
  auth: (auth) =>
    auth.scheme === "bearer"
      ? localStorage.getItem("access_token") || undefined
      : undefined,
})

const handleApiError = (error: Error) => {
  // 403 means signed in with the wrong role, so the session stays. A failed
  // login is also 401, but the login form shows that error itself. A bad
  // candidate link is 401 too and must not sign staff out.
  const code = error instanceof AxiosError && error.response?.data?.detail?.code
  if (
    error instanceof AxiosError &&
    error.response?.status === 401 &&
    code !== "INVALID_CREDENTIALS" &&
    code !== "INVALID_TOKEN"
  ) {
    localStorage.removeItem("access_token")
    window.location.href = "/login"
  }
}
const queryClient = new QueryClient({
  queryCache: new QueryCache({
    onError: handleApiError,
  }),
  mutationCache: new MutationCache({
    onError: handleApiError,
  }),
})

const router = createRouter({ routeTree, context: { queryClient } })
declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router
  }
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ThemeProvider defaultTheme="dark" storageKey="vite-ui-theme">
      <QueryClientProvider client={queryClient}>
        <RouterProvider router={router} />
        <Toaster richColors closeButton />
      </QueryClientProvider>
    </ThemeProvider>
  </StrictMode>,
)
