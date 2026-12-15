import { useMutation, useQueryClient } from "@tanstack/react-query"
import { UserRoundCheck, UserRoundX } from "lucide-react"
import { useState } from "react"

import { type UserPublic, UsersService } from "@/client"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { DropdownMenuItem } from "@/components/ui/dropdown-menu"
import { LoadingButton } from "@/components/ui/loading-button"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

interface AccountStatusActionProps {
  user: UserPublic
  onClose: () => void
}

const AccountStatusAction = ({ user, onClose }: AccountStatusActionProps) => {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const restoring = Boolean(user.deleted_at)
  const action = restoring ? "Restore" : "Deactivate"
  const variant = restoring ? "default" : "destructive"
  const Icon = restoring ? UserRoundCheck : UserRoundX

  const mutation = useMutation({
    mutationFn: async () => {
      const path = { user_id: user.id }
      if (restoring) await UsersService.restoreUser({ path })
      else await UsersService.deleteUser({ path })
    },
    onSuccess: () => {
      showSuccessToast(restoring ? "Account restored" : "Account deactivated")
      setIsOpen(false)
      onClose()
    },
    onError: (error) => {
      handleError.call(showErrorToast, error)
      onClose()
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ["users"] })
    },
  })

  return (
    <Dialog
      open={isOpen}
      onOpenChange={(open) => {
        if (!open && !mutation.isPending) onClose()
      }}
    >
      <DropdownMenuItem
        variant={variant}
        onSelect={(e) => e.preventDefault()}
        onClick={() => setIsOpen(true)}
      >
        <Icon />
        {action} Account
      </DropdownMenuItem>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{action} Account</DialogTitle>
          <DialogDescription>
            <span className="block break-all font-medium text-foreground mb-2">
              {user.email}
            </span>
            {restoring
              ? "This user will be able to sign in again with their existing password."
              : "This user will no longer be able to sign in. Their data will be kept and open interviews will continue."}
          </DialogDescription>
        </DialogHeader>

        <DialogFooter className="mt-4">
          <DialogClose asChild>
            <Button variant="outline" disabled={mutation.isPending}>
              Cancel
            </Button>
          </DialogClose>
          <LoadingButton
            variant={variant}
            type="button"
            onClick={() => mutation.mutate()}
            loading={mutation.isPending}
          >
            {action}
          </LoadingButton>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

export default AccountStatusAction
