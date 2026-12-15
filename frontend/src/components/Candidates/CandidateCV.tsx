import { useMutation, useQueryClient } from "@tanstack/react-query"
import { AxiosError } from "axios"
import { Download, Upload } from "lucide-react"
import { useRef, useState } from "react"
import { toast } from "sonner"

import { CandidatesService } from "@/client"
import { Button } from "@/components/ui/button"
import { handleError } from "@/utils"

export function CandidateCV({
  candidateId,
  hasCV,
  canWrite,
}: {
  candidateId: string
  hasCV: boolean
  canWrite: boolean
}) {
  const cache = useQueryClient()
  const picker = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [error, setError] = useState("")
  const path = { candidate_id: candidateId }
  const upload = useMutation({
    mutationFn: (file: File) =>
      CandidatesService.uploadCv({ path, body: { file } }),
    onError: handleError.bind(setError),
    onSuccess: async () => {
      setFile(null)
      toast.success(hasCV ? "CV replaced" : "CV uploaded")
      await cache.invalidateQueries({ queryKey: ["candidates"] })
    },
  })
  const download = useMutation({
    mutationFn: async () => {
      const { data } = await CandidatesService.downloadCv({
        path,
        responseType: "blob",
      })
      const extension = data.type === "application/pdf" ? "pdf" : "docx"
      const link = document.createElement("a")
      link.href = URL.createObjectURL(data)
      link.download = `candidate-${candidateId}.${extension}`
      link.click()
      setTimeout(() => URL.revokeObjectURL(link.href), 1000)
    },
    onError: (err) =>
      setError(
        err instanceof AxiosError && err.response?.status === 404
          ? "CV not found."
          : "Unable to download CV. Please try again.",
      ),
  })
  const busy = upload.isPending || download.isPending
  return (
    <section
      aria-label="Candidate CV"
      className="grid gap-2 rounded-md border p-3 text-sm"
    >
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-semibold">CV</h2>
        <span className="text-muted-foreground">
          {hasCV ? "Available" : "Not uploaded"}
        </span>
      </div>
      {canWrite && (
        <input
          hidden
          ref={picker}
          type="file"
          aria-label="Choose CV"
          accept=".pdf,.docx"
          disabled={busy}
          onChange={(event) => {
            const selected = event.target.files?.[0]
            event.target.value = ""
            if (!selected) return
            setError("")
            if (
              !/\.(pdf|docx)$/i.test(selected.name) ||
              !selected.size ||
              selected.size > 5 * 1024 * 1024
            ) {
              setError("Choose a non-empty PDF or DOCX file up to 5 MB.")
              return
            }
            setFile(selected)
          }}
        />
      )}
      {file ? (
        <>
          <p className="break-all">{file.name}</p>
          {hasCV && <p>This will permanently replace the current CV.</p>}
          <div className="flex flex-wrap gap-2">
            <Button
              size="sm"
              disabled={busy}
              onClick={() => {
                setError("")
                upload.mutate(file)
              }}
            >
              {upload.isPending
                ? "Uploading..."
                : hasCV
                  ? "Confirm replacement"
                  : "Confirm upload"}
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={busy}
              onClick={() => {
                setFile(null)
                setError("")
              }}
            >
              Cancel
            </Button>
          </div>
        </>
      ) : (
        <>
          {canWrite && (
            <p className="text-muted-foreground">PDF or DOCX, up to 5 MB</p>
          )}
          {(hasCV || canWrite) && (
            <div className="flex flex-wrap gap-2">
              {hasCV && (
                <Button
                  variant="outline"
                  size="sm"
                  disabled={busy}
                  onClick={() => {
                    setError("")
                    download.mutate()
                  }}
                >
                  <Download />
                  {download.isPending ? "Downloading..." : "Download CV"}
                </Button>
              )}
              {canWrite && (
                <Button
                  size="sm"
                  disabled={busy}
                  onClick={() => picker.current?.click()}
                >
                  <Upload />
                  {hasCV ? "Replace CV" : "Upload CV"}
                </Button>
              )}
            </div>
          )}
        </>
      )}
      {error && (
        <p role="alert" className="text-destructive">
          {error}
        </p>
      )}
    </section>
  )
}
