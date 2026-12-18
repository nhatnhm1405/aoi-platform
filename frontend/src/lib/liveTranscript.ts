import { PCM_PROCESSOR, pcmWorkletUrl } from "@/lib/pcmWorklet"

/**
 * Live speech to text of one recording (issue #111). Streams the microphone
 * as 16 kHz PCM over the WebSocket `/candidate/turns/{id}/answer/live` and
 * reports the text heard so far. After `stop`, `result` gives the final text
 * with the server's signature, which `POST .../answer/live` accepts as the
 * answer; or null when live speech to text failed or heard nothing, so the
 * caller can fall back to the recorded WAV.
 */

export type LiveFinal = { text: string; signature: string }
export type LiveState =
  | "connecting"
  | "listening"
  | "finishing"
  | "done"
  | "failed"

type Message =
  | { type: "ready" }
  | { type: "partial"; text: string }
  | { type: "final"; text: string; signature?: string }
  | { type: "error"; code: string }

// Longest wait for the final text after Stop; the server waits up to ~10 s.
const FINAL_TIMEOUT_MS = 20_000

function liveUrl(turnId: string): string {
  const base = import.meta.env.VITE_API_URL || window.location.origin
  const url = new URL(`/api/v1/candidate/turns/${turnId}/answer/live`, base)
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:"
  return url.toString()
}

export class LiveTranscript {
  readonly result: Promise<LiveFinal | null>
  private settle: (value: LiveFinal | null) => void = () => {}
  private settled = false
  private socket: WebSocket | null = null
  private context: AudioContext | null = null
  private node: AudioWorkletNode | null = null
  private waiting: ArrayBuffer[] = []
  private ready = false
  private timer: ReturnType<typeof setTimeout> | null = null

  constructor(
    private readonly token: string,
    private readonly turnId: string,
    private readonly onText: (text: string) => void,
    private readonly onState: (state: LiveState) => void,
  ) {
    this.result = new Promise((resolve) => {
      this.settle = resolve
    })
  }

  /** Never throws: a failure only means the WAV is used instead. */
  async start(stream: MediaStream): Promise<void> {
    this.onState("connecting")
    try {
      if (typeof AudioWorkletNode === "undefined" || !window.WebSocket)
        throw new Error("Unsupported")
      const context = new AudioContext()
      this.context = context
      const url = pcmWorkletUrl()
      try {
        await context.audioWorklet.addModule(url)
      } finally {
        URL.revokeObjectURL(url)
      }
      if (this.settled) return
      const node = new AudioWorkletNode(context, PCM_PROCESSOR)
      this.node = node
      context.createMediaStreamSource(stream).connect(node)
      node.port.onmessage = (event: MessageEvent<ArrayBuffer | string>) =>
        this.audio(event.data)

      const socket = new WebSocket(liveUrl(this.turnId))
      this.socket = socket
      socket.binaryType = "arraybuffer"
      socket.onopen = () => socket.send(JSON.stringify({ token: this.token }))
      socket.onmessage = (event: MessageEvent<string>) =>
        this.message(JSON.parse(event.data) as Message)
      socket.onerror = () => this.finish(null)
      socket.onclose = () => this.finish(null)
    } catch {
      this.finish(null)
    }
  }

  /** The candidate stopped: send what is left, then wait for the final text. */
  stop(): void {
    if (this.settled) return
    this.onState("finishing")
    this.timer = setTimeout(() => this.finish(null), FINAL_TIMEOUT_MS)
    if (this.node) this.node.port.postMessage("flush")
    else this.finish(null)
  }

  /** Discard this recording; `result` gives null. */
  close(): void {
    this.finish(null)
  }

  private audio(data: ArrayBuffer | string): void {
    const socket = this.socket
    if (!socket || this.settled) return
    if (data === "flushed") {
      if (this.ready) socket.send("eof")
      else this.finish(null)
      return
    }
    if (typeof data === "string") return
    if (this.ready) socket.send(data)
    // Kept until the server is ready: the first words are not lost.
    else this.waiting.push(data)
  }

  private message(message: Message): void {
    if (this.settled) return
    if (message.type === "ready") {
      this.ready = true
      for (const chunk of this.waiting.splice(0)) this.socket?.send(chunk)
      this.onState("listening")
    } else if (message.type === "partial") {
      this.onText(message.text)
    } else if (message.type === "final") {
      this.onText(message.text)
      this.finish(
        message.text && message.signature
          ? { text: message.text, signature: message.signature }
          : null,
        true,
      )
    } else {
      this.finish(null)
    }
  }

  private finish(value: LiveFinal | null, heard = false): void {
    if (this.settled) return
    this.settled = true
    if (this.timer) clearTimeout(this.timer)
    this.waiting = []
    const socket = this.socket
    if (socket) {
      socket.onopen = socket.onmessage = socket.onerror = socket.onclose = null
      if (socket.readyState <= WebSocket.OPEN) socket.close()
    }
    if (this.node) {
      this.node.port.onmessage = null
      this.node.disconnect()
    }
    void this.context?.close().catch(() => {})
    this.onState(value || heard ? "done" : "failed")
    this.settle(value)
  }
}
