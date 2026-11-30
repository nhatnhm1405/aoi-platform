import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useNavigate } from "@tanstack/react-router"

import { AuthService, type Body_auth_login as LoginForm } from "@/client"
import { currentUserQueryOptions, isLoggedIn } from "@/lib/auth"
import { handleError } from "@/utils"
import useCustomToast from "./useCustomToast"

const useAuth = () => {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()

  const { data: user } = useQuery({
    ...currentUserQueryOptions,
    enabled: isLoggedIn(),
  })

  const login = async (data: LoginForm) => {
    const response = await AuthService.login({
      body: data,
    })
    localStorage.setItem("access_token", response.data.access_token)
  }

  const loginMutation = useMutation({
    mutationFn: login,
    onSuccess: () => {
      navigate({ to: "/" })
    },
    onError: handleError.bind(showErrorToast),
  })

  const logout = async () => {
    localStorage.removeItem("access_token")
    await navigate({ to: "/login" })
    // The next user in this tab must not see this user's data
    queryClient.clear()
  }

  return {
    loginMutation,
    logout,
    user,
  }
}

export default useAuth
