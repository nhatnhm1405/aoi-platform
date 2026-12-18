import { createFileRoute } from "@tanstack/react-router"
import { Copy, Mic, Square } from "lucide-react"
import { useState } from "react"

import {
  type LiveSttRow,
  useLiveStt,
} from "@/components/Prototype/LiveStt/useLiveStt"
import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"

/**
 * Live transcript next to Gemini STT (issue #85). Development only: it needs
 * the /dev endpoints and the livestt service of compose.livestt.yml.
 */
export const Route = createFileRoute("/prototype/live-stt")({
  component: LiveStt,
})

// Each question has a short sample answer with IT terms, to read aloud when
// demoing, so every engine can be compared on the same known text.
const questions = [
  {
    question:
      "Bạn hãy giới thiệu một dự án gần đây đã dùng PostgreSQL và Docker.",
    sample:
      "Dự án gần nhất của em là một hệ thống đặt lịch phỏng vấn. Backend viết bằng Python với FastAPI, dữ liệu lưu trong PostgreSQL. Em đóng gói mọi service bằng Docker và chạy local bằng Docker Compose.",
  },
  {
    question: "Khi API trả lời chậm, bạn tìm nguyên nhân như thế nào?",
    sample:
      "Đầu tiên em xem log và thời gian xử lý của từng endpoint. Nếu chậm ở database thì em dùng EXPLAIN để kiểm tra câu SQL và thêm index. Với dữ liệu đọc nhiều, em có thể cache bằng Redis.",
  },
  {
    question:
      "Bạn phân biệt REST API và WebSocket ra sao, khi nào dùng cái nào?",
    sample:
      "REST API theo kiểu request và response qua HTTP, phù hợp cho các thao tác thêm sửa xóa bình thường. WebSocket giữ một kết nối mở hai chiều, nên em dùng cho chat hoặc live transcript cần cập nhật theo thời gian thực.",
  },
]

// Order of the live columns; an engine the service adds later goes last.
const engineOrder = ["gemini-live", "sherpa", "whisper", "vosk"]

function engineNames(names: string[]): string[] {
  const rank = (name: string) => {
    const i = engineOrder.indexOf(name)
    return i === -1 ? engineOrder.length : i
  }
  return [...names].sort((a, b) => rank(a) - rank(b))
}

function seconds(ms: number | undefined) {
  return ms === undefined ? "–" : `${(ms / 1000).toFixed(1)} s`
}

function toMarkdown(rows: LiveSttRow[]): string {
  const cell = (text: string | null | undefined) =>
    (text ?? "–").replace(/\|/g, "\\|")
  const engines = engineNames([
    ...new Set(rows.flatMap((row) => Object.keys(row.live))),
  ])
  const header = [
    "#",
    "Audio",
    ...engines.flatMap((e) => [`${e} first`, `${e} after Stop`]),
    "Gemini after Stop",
    "Gemini STT (server)",
    ...engines,
    "Gemini",
    "Note",
  ]
  const lines = [
    `| ${header.join(" | ")} |`,
    `|${header.map(() => "---").join("|")}|`,
    ...[...rows].reverse().map((row) => {
      const values = [
        String(row.id),
        `${row.audioSeconds.toFixed(1)} s`,
        ...engines.flatMap((e) => [
          seconds(row.live[e]?.firstMs),
          seconds(row.live[e]?.afterStopMs),
        ]),
        seconds(row.geminiAfterStopMs),
        seconds(row.geminiServerMs),
        ...engines.map((e) => cell(row.live[e]?.text)),
        cell(row.gemini),
        cell(row.note),
      ]
      return `| ${values.join(" | ")} |`
    }),
  ]
  return lines.join("\n")
}

function LiveStt() {
  const { phase, views, error, rows, start, stop } = useLiveStt()
  const [questionIndex, setQuestionIndex] = useState(0)
  const [copied, setCopied] = useState(false)
  const question = questions[questionIndex]
  const busy = phase !== "idle"
  const liveEngines = engineNames(Object.keys(views))

  const copy = async () => {
    await navigator.clipboard.writeText(toMarkdown(rows))
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 pb-16 sm:px-6">
      <div>
        <h1 className="text-lg font-semibold">Live transcript vs Gemini STT</h1>
        <p className="text-sm text-muted-foreground">
          Development test for issue #85. Speak an answer: Gemini Live (with
          AI_PROVIDER=gemini; the audio goes to Google) and sherpa-onnx on this
          machine show the words while you speak; after Stop the same answer
          goes to Gemini as one recording. Nothing is stored here.
        </p>
      </div>

      <div className="flex flex-col gap-2">
        {questions.map((item, i) => (
          <button
            key={item.question}
            type="button"
            disabled={busy}
            onClick={() => setQuestionIndex(i)}
            className={cn(
              "rounded-lg border px-3 py-2 text-left text-sm disabled:opacity-60",
              i === questionIndex && "border-foreground",
            )}
          >
            {item.question}
          </button>
        ))}
      </div>

      <div className="rounded-lg bg-secondary px-4 py-3">
        <div className="mb-1 text-xs font-medium text-muted-foreground">
          Sample answer to read aloud
        </div>
        <p className="leading-relaxed">{question.sample}</p>
      </div>

      <div className="flex items-center gap-3">
        {phase === "recording" ? (
          <Button onClick={() => void stop()}>
            <Square />
            Stop
          </Button>
        ) : (
          <Button disabled={busy} onClick={() => void start(question.question)}>
            <Mic />
            {phase === "starting"
              ? "Starting…"
              : phase === "finishing"
                ? "Waiting for all…"
                : "Start"}
          </Button>
        )}
        {error && <span className="text-sm text-destructive">{error}</span>}
      </div>

      {liveEngines.length === 0 ? (
        <div className="min-h-24 rounded-lg border p-4 text-muted-foreground">
          {phase === "idle" ? "Live text appears here." : "Connecting…"}
        </div>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {liveEngines.map((engine) => {
            const view = views[engine]
            return (
              <div
                key={engine}
                className="min-h-24 rounded-lg border p-4 leading-relaxed"
              >
                <div className="mb-1 text-xs font-medium">
                  {engine}
                  {view.detail && (
                    <span className="font-normal text-muted-foreground">
                      {" "}
                      · {view.detail}
                    </span>
                  )}
                </div>
                {view.segments.length === 0 && !view.partial ? (
                  <span className="text-muted-foreground">
                    {phase === "recording" ? "Listening…" : "–"}
                  </span>
                ) : (
                  <>
                    <span>{view.segments.join(" ")}</span>{" "}
                    <span className="text-muted-foreground">
                      {view.partial}
                    </span>
                  </>
                )}
              </div>
            )
          })}
        </div>
      )}

      {rows.length > 0 && (
        <div className="flex flex-col gap-2">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-medium">Results</h2>
            <Button size="sm" variant="outline" onClick={() => void copy()}>
              <Copy />
              {copied ? "Copied" : "Copy as Markdown"}
            </Button>
          </div>
          {rows.map((row) => {
            const engines = engineNames(Object.keys(row.live))
            return (
              <div key={row.id} className="rounded-lg border p-3 text-sm">
                <div className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground tabular-nums">
                  <span>#{row.id}</span>
                  <span>audio {row.audioSeconds.toFixed(1)} s</span>
                  {engines.map((e) => (
                    <span key={e}>
                      {e} first {seconds(row.live[e].firstMs)}, after Stop{" "}
                      {seconds(row.live[e].afterStopMs)}
                    </span>
                  ))}
                  <span>
                    Gemini after Stop {seconds(row.geminiAfterStopMs)} (STT{" "}
                    {seconds(row.geminiServerMs)})
                  </span>
                </div>
                <div className="grid gap-3 md:grid-cols-3">
                  {engines.map((e) => (
                    <div key={e}>
                      <div className="text-xs font-medium">{e}</div>
                      <p className="break-words">{row.live[e].text ?? "–"}</p>
                    </div>
                  ))}
                  <div>
                    <div className="text-xs font-medium">Gemini</div>
                    <p className="break-words">{row.gemini ?? "–"}</p>
                  </div>
                </div>
                {row.note && (
                  <p className="mt-2 text-xs text-destructive">{row.note}</p>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
