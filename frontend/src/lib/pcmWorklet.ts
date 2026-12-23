/**
 * AudioWorklet that turns the microphone into 16 kHz mono 16-bit PCM, the
 * format of the live answer WebSocket (issue #111, from the #85 spike). It
 * averages the input over each output sample (a cheap low-pass), posts
 * ~100 ms chunks as ArrayBuffers, and on "flush" posts what is left followed
 * by "flushed".
 *
 * Kept as a string and loaded from a Blob URL so it needs no bundler setup.
 */
const source = `
const TARGET_RATE = 16000
const CHUNK = 1600

class Pcm16k extends AudioWorkletProcessor {
  constructor() {
    super()
    this.step = sampleRate / TARGET_RATE
    this.edge = this.step
    this.seen = 0
    this.sum = 0
    this.count = 0
    this.out = new Int16Array(CHUNK)
    this.length = 0
    this.port.onmessage = (event) => {
      if (event.data === "flush") {
        this.emit()
        this.port.postMessage("flushed")
      }
    }
  }

  emit() {
    if (this.length === 0) return
    const chunk = this.out.slice(0, this.length)
    this.port.postMessage(chunk.buffer, [chunk.buffer])
    this.length = 0
  }

  process(inputs) {
    const channel = inputs[0] && inputs[0][0]
    if (!channel) return true
    for (let i = 0; i < channel.length; i++) {
      this.sum += channel[i]
      this.count++
      this.seen++
      if (this.seen >= this.edge) {
        const value = Math.max(-1, Math.min(1, this.sum / this.count))
        this.out[this.length++] = value < 0 ? value * 0x8000 : value * 0x7fff
        this.sum = 0
        this.count = 0
        this.edge += this.step
        if (this.length === CHUNK) this.emit()
      }
    }
    return true
  }
}

registerProcessor("pcm-16k", Pcm16k)
`

export const PCM_PROCESSOR = "pcm-16k"

export function pcmWorkletUrl(): string {
  return URL.createObjectURL(
    new Blob([source], { type: "application/javascript" }),
  )
}
