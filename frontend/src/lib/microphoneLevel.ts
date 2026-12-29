/** Reads how loud a microphone is. Never throws: without it the level is 0. */
export class MicrophoneLevel {
  private context: AudioContext | null = null
  private analyser: AnalyserNode | null = null
  private samples = new Float32Array(0)

  constructor(stream: MediaStream) {
    try {
      this.context = new AudioContext()
      this.analyser = this.context.createAnalyser()
      this.analyser.fftSize = 1024
      this.samples = new Float32Array(this.analyser.fftSize)
      this.context.createMediaStreamSource(stream).connect(this.analyser)
      void this.context.resume().catch(() => {})
    } catch {
      this.close()
    }
  }

  /** 0 for a quiet room (-55 dB) up to 1 for a loud voice (-15 dB). */
  read(): number {
    if (!this.analyser) return 0
    this.analyser.getFloatTimeDomainData(this.samples)
    let sum = 0
    for (const sample of this.samples) sum += sample * sample
    const decibels = 10 * Math.log10(sum / this.samples.length + 1e-12)
    return Math.min(1, Math.max(0, (decibels + 55) / 40))
  }

  close(): void {
    this.analyser = null
    void this.context?.close().catch(() => {})
    this.context = null
  }
}
