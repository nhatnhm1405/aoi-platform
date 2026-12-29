/**
 * The central icon of the interview room (issue #137). One living object:
 * seven strokes, each a line of N points. Every state is a pose of the same
 * strokes and every transition moves those points, so nothing is swapped.
 * Shapes, durations and easings come from the approved prototype.
 */
export type IconShape =
  "loading" | "speaking" | "yourTurn" | "recording" | "review" | "done"

type Point = [number, number]
type Pose = { p: Float64Array; w: Float64Array; o: Float64Array }
type Via = "swirl" | "open" | "settle" | "fade"
type Context = { reduced: boolean; voice: number[] }

export const BAR_COUNT = 7
const N = 24
const TAU = Math.PI * 2
const RAD = Math.PI / 180

/** Milliseconds, except turnIn/turnOut (degrees) and drop (stroke width). */
const M = {
  swirlIn: 270,
  swirlOut: 330,
  turnIn: 200,
  turnOut: 160,
  drop: 21,
  open: 420,
  openStagger: 45,
  settle: 380,
  tick: 250,
  circleAt: 200,
  circle: 350,
  pop: 160,
  unwindCircle: 320,
  shake: 360,
  fade: 150,
  loadingLoop: 900,
  speakingLoop: 5200,
  spread: 75,
  breatheLoop: 3000,
  typingLoop: 1400,
  voiceUp: 14,
  voiceDown: 60,
}

/** From the start of the swirl until the circle around the tick has closed. */
export const DONE_MS = M.swirlIn + M.circleAt + M.circle + M.pop

/** Same result as a CSS cubic-bezier(). */
function bezier(x1: number, y1: number, x2: number, y2: number) {
  const f = (a: number, b: number, t: number) =>
    ((1 - 3 * b + 3 * a) * t + (3 * b - 6 * a)) * t * t + 3 * a * t
  return (x: number) => {
    if (x <= 0) return 0
    if (x >= 1) return 1
    let lo = 0
    let hi = 1
    let t = x
    for (let i = 0; i < 18; i++) {
      if (f(x1, x2, t) < x) lo = t
      else hi = t
      t = (lo + hi) / 2
    }
    return f(y1, y2, t)
  }
}

const E = {
  in: bezier(0.7, 0, 0.85, 0.45),
  curl: bezier(0.45, 0, 0.8, 0.7),
  unwind: bezier(0.2, 1.45, 0.4, 1),
  twist: bezier(0.2, 0.75, 0.3, 1),
  circle: bezier(0.6, 0, 0.3, 1),
  open: bezier(0.2, 1.35, 0.35, 1),
  settle: bezier(0.2, 1.5, 0.4, 1),
  tick: bezier(0.65, 0, 0.35, 1),
}

const clamp01 = (value: number) => Math.min(1, Math.max(0, value))

const newPose = (): Pose => ({
  p: new Float64Array(BAR_COUNT * N * 2),
  w: new Float64Array(BAR_COUNT),
  o: new Float64Array(BAR_COUNT).fill(1),
})

function copyPose(to: Pose, from: Pose) {
  to.p.set(from.p)
  to.w.set(from.w)
  to.o.set(from.o)
}

/** N points at equal distances along a line. */
function resample(points: Point[]): Point[] {
  const distance = [0]
  for (let i = 1; i < points.length; i++)
    distance.push(
      distance[i - 1] +
        Math.hypot(
          points[i][0] - points[i - 1][0],
          points[i][1] - points[i - 1][1],
        ),
    )
  const total = distance[distance.length - 1]
  const out: Point[] = []
  let k = 1
  for (let j = 0; j < N; j++) {
    const s = (total * j) / (N - 1)
    while (k < points.length - 1 && distance[k] < s) k++
    const length = distance[k] - distance[k - 1]
    const u = length ? (s - distance[k - 1]) / length : 0
    out.push([
      points[k - 1][0] + (points[k][0] - points[k - 1][0]) * u,
      points[k - 1][1] + (points[k][1] - points[k - 1][1]) * u,
    ])
  }
  return out
}

/** The chat bubble outline, drawn by the two outer bars on each side. */
const BUBBLE: Record<number, Point[]> = (() => {
  const left = -52
  const right = 52
  const top = -43
  const bottom = 33
  const r = 35
  const tip: Point = [45, 45]
  const middle = (top + bottom) / 2
  const arc = (cx: number, cy: number, from: number, to: number): Point[] =>
    Array.from({ length: 25 }, (_, i) => {
      const a = (from + ((to - from) * i) / 24) * RAD
      return [cx + r * Math.cos(a), cy + r * Math.sin(a)]
    })
  return {
    0: resample([
      [left, middle],
      ...arc(left + r, bottom - r, 180, 90),
      [0, bottom],
    ]),
    1: resample([
      [0, top],
      ...arc(left + r, top + r, 270, 180),
      [left, middle],
    ]),
    5: resample([tip, [21, bottom], [0, bottom]]),
    6: resample([
      [0, top],
      ...arc(right - r, top + r, -90, 0),
      ...arc(right - r, bottom - r, 0, 9),
      tip,
    ]),
  }
})()

const TICK: Point[] = [
  [-21, 1.5],
  [-6.5, 16],
  [21, -14],
]
const CORNER = (() => {
  const short = Math.hypot(14.5, 14.5)
  return short / (short + Math.hypot(27.5, 30))
})()

function tickAt(u: number): Point {
  const [a, b, s] =
    u <= CORNER
      ? [TICK[0], TICK[1], u / CORNER]
      : [TICK[1], TICK[2], (u - CORNER) / (1 - CORNER)]
  return [a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s]
}

/** Bars 0-1 make the short leg and 2-6 the long one: the corner is a joint. */
function tickPosition(i: number, j: number) {
  const s = j / (N - 1)
  return i < 2
    ? (CORNER * (i + s)) / 2
    : CORNER + ((1 - CORNER) * (i - 2 + s)) / 5
}

function setBar(
  pose: Pose,
  i: number,
  x: number,
  cy: number,
  half: number,
  width: number,
) {
  for (let j = 0; j < N; j++) {
    const k = (i * N + j) * 2
    pose.p[k] = x
    pose.p[k + 1] = cy - half + (2 * half * j) / (N - 1)
  }
  pose.w[i] = width
}

/* Half heights by distance from the middle bar, so both sides mirror. */
const REST = [11, 8, 5.5, 3.5]
const SPEAK = [25, 14, 10, 6]
const RECORD = [44, 32, 22, 13]
const REVIEW = [30, 14, 20, 9]

/** Spoken rhythm with two pauses: start in ms, strength. */
const SYLLABLES = [
  [0, 0.8],
  [290, 1],
  [650, 0.6],
  [950, 0.9],
  [1260, 0.5],
  [2000, 0.7],
  [2280, 1],
  [2620, 0.65],
  [3020, 0.95],
  [3730, 0.55],
  [3980, 0.85],
  [4290, 0.45],
]

function speech(time: number) {
  const t = ((time % M.speakingLoop) + M.speakingLoop) % M.speakingLoop
  let quiet = 1
  for (const [at, strength] of SYLLABLES) {
    const x = t - at
    if (x > 0 && x < 500)
      quiet *=
        1 -
        strength *
          (x < 170
            ? Math.sin(((x / 170) * Math.PI) / 2)
            : Math.cos((((x - 170) / 330) * Math.PI) / 2)) **
            2
  }
  return 1 - quiet
}

/** Seven bars on one line: only the height changes, the middle is tallest. */
function setBars(pose: Pose, half: (distance: number) => number) {
  let h = half(0)
  setBar(pose, 3, 0, 0, h, 8)
  for (let d = 1; d < 4; d++) {
    h = Math.min(half(d), h * 0.94)
    setBar(pose, 3 - d, -14 * d, 0, h, 8)
    setBar(pose, 3 + d, 14 * d, 0, h, 8)
  }
}

const DOT_OF_BAR = [0, 0, 1, 1, 1, 2, 2]

const POSES: Record<IconShape, (pose: Pose, t: number, c: Context) => void> = {
  loading(pose, t, c) {
    for (let i = 0; i < BAR_COUNT; i++) {
      const dot = DOT_OF_BAR[i]
      const s = (Math.sin((t / M.loadingLoop) * TAU - dot * 0.95) + 1) / 2
      setBar(pose, i, (dot - 1) * 27, c.reduced ? 0 : 6 - 17 * s * s, 0, 15)
      if (c.reduced) pose.o[i] = 0.35 + 0.65 * s
    }
  },
  speaking(pose, t, c) {
    if (c.reduced) {
      setBars(pose, (d) => REST[d] + SPEAK[d] * 0.5)
      for (let i = 0; i < BAR_COUNT; i++)
        pose.o[i] = 0.4 + 0.6 * speech(t - Math.abs(i - 3) * M.spread)
    } else setBars(pose, (d) => REST[d] + SPEAK[d] * speech(t - d * M.spread))
  },
  yourTurn(pose, t, c) {
    const zoom = c.reduced ? 1 : 1 + 0.028 * Math.sin((t / M.breatheLoop) * TAU)
    for (const i of [0, 1, 5, 6]) {
      for (let j = 0; j < N; j++) {
        const k = (i * N + j) * 2
        pose.p[k] = BUBBLE[i][j][0] * zoom
        pose.p[k + 1] = BUBBLE[i][j][1] * zoom
      }
      pose.w[i] = 8
    }
    for (let n = 0; n < 3; n++) {
      const s = (Math.sin((t / M.typingLoop) * TAU - n * 0.95) + 1) / 2
      const size = c.reduced ? 0.5 : s * s
      setBar(pose, n + 2, (n - 1) * 19 * zoom, -5 * zoom, 0, 7.5 + 4 * size)
      if (c.reduced) pose.o[n + 2] = 0.4 + 0.6 * s
    }
  },
  recording(pose, t, c) {
    setBars(
      pose,
      (d) =>
        c.voice[d] * RECORD[d] * (0.84 + 0.16 * Math.sin(t / 31 + d * 2.3)),
    )
  },
  review(pose) {
    for (let i = 0; i < BAR_COUNT; i++)
      setBar(pose, i, (i - 3) * 14, 0, REVIEW[Math.abs(i - 3)], 8)
  },
  done(pose) {
    setTick(pose, 1)
  },
}

function setTick(pose: Pose, drawn: number) {
  for (let i = 0; i < BAR_COUNT; i++) {
    for (let j = 0; j < N; j++) {
      const k = (i * N + j) * 2
      const point = tickAt(Math.min(tickPosition(i, j), drawn))
      pose.p[k] = point[0]
      pose.p[k + 1] = point[1]
    }
    pose.w[i] = 7
  }
}

const isStill = (shape: IconShape) => shape === "review" || shape === "done"

function viaFor(from: IconShape, to: IconShape): Via {
  if (to === "recording") return "open"
  if (from === "recording" && to === "review") return "settle"
  return "swirl"
}

export class LivingIconAnimation {
  private now = 0
  private last = 0
  private frame = 0
  /** When the current shape was chosen, on this animation's own clock. */
  private since = 0
  private transition: { via: Via; from: Pose } | null = null
  private shakeAt = -1
  private circle: number
  private circleFrom = 0
  private pop = 1
  private voice = [0, 0, 0, 0]
  private readonly current = newPose()
  private readonly target = newPose()
  private readonly motion = window.matchMedia(
    "(prefers-reduced-motion: reduce)",
  )
  private readonly bars: SVGPathElement[]
  private readonly ring: SVGPathElement
  private readonly group: SVGGElement

  /** The first shape is shown at once, without a transition. */
  constructor(
    svg: SVGSVGElement,
    private shape: IconShape,
    private readonly getLevel: () => number,
  ) {
    this.bars = [...svg.querySelectorAll<SVGPathElement>("[data-bar]")]
    this.ring = svg.querySelector<SVGPathElement>("[data-ring]")!
    this.group = svg.querySelector<SVGGElement>("g")!
    this.circle = shape === "done" ? 1 : 0
    this.draw(0)
    this.wake()
  }

  change(shape: IconShape) {
    if (shape === this.shape) return
    const from = newPose()
    copyPose(from, this.current)
    this.transition = {
      via: this.motion.matches ? "fade" : viaFor(this.shape, shape),
      from,
    }
    this.circleFrom = this.circle
    this.since = this.now
    this.shape = shape
    if (shape === "recording") this.voice = [0, 0, 0, 0]
    this.wake()
  }

  shake() {
    if (this.motion.matches) return
    this.shakeAt = this.now
    this.wake()
  }

  destroy() {
    cancelAnimationFrame(this.frame)
  }

  private wake() {
    if (this.frame) return
    this.last = 0
    this.frame = requestAnimationFrame(this.tick)
  }

  private readonly tick = (time: number) => {
    this.frame = 0
    // A hidden tab stops frames: catch up slowly instead of jumping.
    const elapsed = this.last ? Math.min(80, time - this.last) : 0
    this.last = time
    this.draw(elapsed)
    if (
      this.transition ||
      this.circleFrom ||
      this.shakeAt >= 0 ||
      !isStill(this.shape)
    )
      this.frame = requestAnimationFrame(this.tick)
  }

  private draw(elapsed: number) {
    this.now += elapsed
    if (this.shape === "recording") this.followVoice(elapsed)
    const opacity = this.compute()
    this.updateCircle()
    this.paint(opacity)
  }

  /** The level moves outward from the middle bar. */
  private followVoice(elapsed: number) {
    let source = this.getLevel()
    for (let i = 0; i < this.voice.length; i++) {
      const speed = source > this.voice[i] ? M.voiceUp : M.voiceDown
      this.voice[i] +=
        (source - this.voice[i]) * (1 - Math.exp(-elapsed / speed))
      source = this.voice[i]
    }
  }

  /** The circle exists only around the tick, and unwinds the way it came. */
  private updateCircle() {
    const t = this.now - this.since
    const via = this.transition?.via
    this.pop = 1
    if (via === "fade") {
      this.circle =
        t < M.fade / 2 ? this.circleFrom : this.shape === "done" ? 1 : 0
      return
    }
    if (this.shape !== "done") {
      const u = clamp01(t / M.unwindCircle)
      this.circle = this.circleFrom * (1 - E.circle(u))
      if (u >= 1 || !this.circleFrom) {
        this.circle = 0
        this.circleFrom = 0
      }
      return
    }
    this.circleFrom = 0
    if (!via) {
      this.circle = 1
      return
    }
    const q = t - M.swirlIn - M.circleAt
    this.circle = E.circle(clamp01(q / M.circle))
    this.pop = 1 + 0.06 * Math.sin(Math.PI * clamp01((q - M.circle) / M.pop))
  }

  /** Works out the current pose and returns the opacity of the whole icon. */
  private compute(): number {
    const { current, target, transition } = this
    const t = this.now - this.since
    target.o.fill(1)
    POSES[this.shape](target, t, {
      reduced: this.motion.matches,
      voice: this.voice,
    })
    if (!transition) {
      copyPose(current, target)
      return 1
    }
    const { via, from } = transition

    if (via === "fade") {
      const half = M.fade / 2
      if (t < half) {
        copyPose(current, from)
        return 1 - t / half
      }
      copyPose(current, target)
      if (t >= M.fade) this.transition = null
      return Math.min(1, (t - half) / half)
    }

    if (via === "swirl") {
      if (t < M.swirlIn) {
        const k = E.in(t / M.swirlIn)
        const a = E.curl(t / M.swirlIn)
        this.twist(from, 1 - k, (r) => M.turnIn * a * (1.45 - 0.8 * r), k ** 3)
      } else if (this.shape === "done") this.drawTick(t - M.swirlIn)
      else {
        const q = clamp01((t - M.swirlIn) / M.swirlOut)
        const left = 1 - E.twist(q)
        this.twist(
          target,
          E.unwind(q),
          (r) => -M.turnOut * left * (0.55 + 0.8 * r),
          left,
        )
        if (q >= 1) this.transition = null
      }
      return 1
    }

    // "open" and "settle" move straight to the new pose, without a swirl.
    const open = via === "open"
    let ended = true
    for (let i = 0; i < BAR_COUNT; i++) {
      const wait = open ? Math.floor(Math.abs(i - 3) / 2) * M.openStagger : 0
      const length = open ? M.open - M.openStagger : M.settle
      const u = clamp01((t - wait) / length)
      const k = (open ? E.open : E.settle)(u)
      if (u < 1) ended = false
      for (let j = i * N * 2; j < (i + 1) * N * 2; j++)
        current.p[j] = from.p[j] + (target.p[j] - from.p[j]) * k
      current.w[i] = from.w[i] + (target.w[i] - from.w[i]) * clamp01(k)
      current.o[i] = 1
    }
    if (ended) this.transition = null
    return 1
  }

  /** One stroke that grows out of the drop. */
  private drawTick(t: number) {
    const { current, target } = this
    setTick(target, E.tick(clamp01(t / M.tick)))
    const m = E.twist(clamp01(t / 110))
    copyPose(current, target)
    for (let k = 0; k < current.p.length; k++) current.p[k] *= m
    for (let i = 0; i < BAR_COUNT; i++)
      current.w[i] = M.drop + (target.w[i] - M.drop) * m
    if (t >= M.circleAt + M.circle + M.pop) this.transition = null
  }

  /** Spirals a pose around the centre and thickens it toward one drop. */
  private twist(
    pose: Pose,
    radius: number,
    degrees: (distance: number) => number,
    drop: number,
  ) {
    const { current } = this
    for (let k = 0; k < pose.p.length; k += 2) {
      const x = pose.p[k]
      const y = pose.p[k + 1]
      const a = degrees(Math.min(1, Math.hypot(x, y) / 56)) * RAD
      const cos = Math.cos(a) * radius
      const sin = Math.sin(a) * radius
      current.p[k] = x * cos - y * sin
      current.p[k + 1] = x * sin + y * cos
    }
    for (let i = 0; i < BAR_COUNT; i++) {
      current.w[i] = pose.w[i] + (M.drop - pose.w[i]) * drop
      current.o[i] = 1
    }
  }

  private paint(opacity: number) {
    const { p, w, o } = this.current
    for (let i = 0; i < BAR_COUNT; i++) {
      let d = ""
      for (let j = 0; j < N; j++) {
        const k = (i * N + j) * 2
        // A tiny offset keeps a dot (a line of no length) visible.
        const y = p[k + 1] + (j === N - 1 ? 0.01 : 0)
        d += `${j ? "L" : "M"}${p[k].toFixed(2)} ${y.toFixed(2)}`
      }
      const bar = this.bars[i]
      bar.setAttribute("d", d)
      bar.setAttribute("stroke-width", w[i].toFixed(2))
      bar.setAttribute("stroke-opacity", o[i].toFixed(2))
    }
    this.ring.setAttribute("stroke-dasharray", `${this.circle.toFixed(4)} 2`)
    this.ring.setAttribute("opacity", this.circle > 0.001 ? "1" : "0")
    let x = 0
    if (this.shakeAt >= 0) {
      const u = (this.now - this.shakeAt) / M.shake
      if (u >= 1) this.shakeAt = -1
      else x = 9 * Math.sin(u * TAU * 2.5) * (1 - u)
    }
    this.group.setAttribute(
      "transform",
      `translate(${x.toFixed(2)} 0) scale(${this.pop.toFixed(4)})`,
    )
    this.group.setAttribute("opacity", opacity.toFixed(3))
  }
}
