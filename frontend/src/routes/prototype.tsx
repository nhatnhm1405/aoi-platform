import {
  createFileRoute,
  Link,
  Outlet,
  useRouterState,
} from "@tanstack/react-router"
import { useEffect } from "react"

export const Route = createFileRoute("/prototype")({
  component: PrototypeLayout,
  head: () => ({
    meta: [{ title: "AOI" }],
    links: [
      { rel: "preconnect", href: "https://fonts.googleapis.com" },
      {
        rel: "stylesheet",
        href: "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap",
      },
    ],
  }),
})

const screens = [
  "/prototype/confirm",
  "/prototype/check",
  "/prototype/interview",
  "/prototype/complete",
] as const

const navItem =
  "grid size-7 place-items-center rounded-full text-xs text-muted-foreground hover:bg-secondary"
const navActive = {
  className: "bg-foreground text-background hover:bg-foreground",
}

function PrototypeLayout() {
  const pathname = useRouterState({ select: (s) => s.location.pathname })

  // The prototype is light only. Drop the app's dark class while mounted.
  useEffect(() => {
    const root = document.documentElement
    const hadDark = root.classList.contains("dark")
    root.classList.remove("dark")
    return () => {
      if (hadDark) root.classList.add("dark")
    }
  }, [])

  return (
    <div className="aoi-proto flex min-h-dvh flex-col bg-background text-foreground antialiased">
      <header className="flex h-14 shrink-0 items-center px-6">
        <span className="text-sm font-semibold tracking-tight">AOI</span>
      </header>
      <main
        key={pathname}
        className="flex flex-1 animate-in flex-col fade-in duration-300"
      >
        <Outlet />
      </main>
      {import.meta.env.DEV && (
        <nav className="fixed bottom-4 left-4 flex gap-1 rounded-full border bg-background/90 p-1 shadow-sm backdrop-blur">
          <Link
            to="/prototype/join/$token"
            params={{ token: "demo" }}
            className={navItem}
            activeProps={navActive}
          >
            1
          </Link>
          {screens.map((to, i) => (
            <Link key={to} to={to} className={navItem} activeProps={navActive}>
              {i + 2}
            </Link>
          ))}
        </nav>
      )}
    </div>
  )
}
