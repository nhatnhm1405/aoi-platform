import { EllipsisVertical } from "lucide-react"
import { useState } from "react"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import AccountStatusAction from "./AccountStatusAction"
import type { UserTableData } from "./columns"
import EditUser from "./EditUser"

interface UserActionsMenuProps {
  user: UserTableData
}

export const UserActionsMenu = ({ user }: UserActionsMenuProps) => {
  const [open, setOpen] = useState(false)
  if (user.isCurrentUser) return null

  const close = () => setOpen(false)

  return (
    <DropdownMenu open={open} onOpenChange={setOpen}>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          aria-label={`Actions for ${user.email}`}
        >
          <EllipsisVertical />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        {!user.deleted_at && <EditUser user={user} onSuccess={close} />}
        <AccountStatusAction user={user} onClose={close} />
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
