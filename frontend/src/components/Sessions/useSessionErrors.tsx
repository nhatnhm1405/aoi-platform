import { useQueryClient } from "@tanstack/react-query"
import axios from "axios"
import { useState } from "react"
import { toast } from "sonner"

import { handleError } from "@/utils"

export function useSessionErrors(sessionId: string) {
  const cache = useQueryClient()
  const [messages, setMessages] = useState<string[]>([])

  function onError(error: Error) {
    const detail = axios.isAxiosError(error)
      ? error.response?.data?.detail
      : undefined
    if (detail?.code === "SESSION_LOCKED") {
      toast.error("This session can no longer be edited or cancelled.")
      void cache.invalidateQueries({
        queryKey: ["sessions", "detail", sessionId],
      })
    }
    if (detail?.code === "SESSION_NOT_READY" && detail.errors?.length) {
      setMessages(detail.errors)
    } else {
      handleError.call((message) => setMessages([message]), error)
    }
  }

  return {
    onError,
    clearErrors: () => setMessages([]),
    errors: messages.length > 0 && (
      <div role="alert" className="text-destructive">
        {messages.map((message) => (
          <p key={message}>{message}</p>
        ))}
      </div>
    ),
  }
}
