import {
  BookOpen,
  BriefcaseBusiness,
  ClipboardList,
  ContactRound,
  Home,
  Users,
} from "lucide-react"

import { SidebarAppearance } from "@/components/Common/Appearance"
import { Logo } from "@/components/Common/Logo"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarHeader,
} from "@/components/ui/sidebar"
import useAuth from "@/hooks/useAuth"
import type { Role } from "@/lib/auth"
import { type Item, Main } from "./Main"
import { User } from "./User"

const menu: (Item & { roles: Role[] })[] = [
  { icon: Home, title: "Dashboard", path: "/", roles: ["admin", "hr"] },
  {
    icon: BriefcaseBusiness,
    title: "Job Positions",
    path: "/job-positions",
    roles: ["admin", "hr"],
  },
  { icon: Users, title: "Users", path: "/admin", roles: ["admin"] },
  {
    icon: ContactRound,
    title: "Candidates",
    path: "/candidates",
    roles: ["admin", "hr"],
  },
  {
    icon: BookOpen,
    title: "Question Bank",
    path: "/questions",
    roles: ["admin", "hr"],
  },
  {
    icon: ClipboardList,
    title: "Sessions",
    path: "/sessions",
    roles: ["admin", "hr"],
  },
]

export function AppSidebar() {
  const { user: currentUser } = useAuth()

  const items = currentUser
    ? menu.filter((item) => item.roles.includes(currentUser.role))
    : []

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader className="px-4 py-6 group-data-[collapsible=icon]:px-0 group-data-[collapsible=icon]:items-center">
        <Logo variant="responsive" />
      </SidebarHeader>
      <SidebarContent>
        <Main items={items} />
      </SidebarContent>
      <SidebarFooter>
        <SidebarAppearance />
        <User user={currentUser} />
      </SidebarFooter>
    </Sidebar>
  )
}

export default AppSidebar
