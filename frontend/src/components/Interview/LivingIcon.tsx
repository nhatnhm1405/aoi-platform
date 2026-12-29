import { useEffect, useId, useRef } from "react"

import {
  BAR_COUNT,
  type IconShape,
  LivingIconAnimation,
} from "@/lib/livingIcon"
import { cn } from "@/lib/utils"

const BARS = Array.from({ length: BAR_COUNT }, (_, i) => i)

const silent = () => 0

/** Decorative: say the state in text for screen readers next to it. */
export function LivingIcon({
  shape,
  getLevel = silent,
  shake = 0,
  className,
}: {
  shape: IconShape
  /** Microphone level from 0 to 1, read on every frame while recording. */
  getLevel?: () => number
  /** Raise it to shake the icon once. */
  shake?: number
  className?: string
}) {
  const gradient = useId()
  const svg = useRef<SVGSVGElement>(null)
  const animation = useRef<LivingIconAnimation | null>(null)
  const latest = useRef({ shape, getLevel })
  latest.current = { shape, getLevel }

  useEffect(() => {
    const created = new LivingIconAnimation(
      svg.current!,
      latest.current.shape,
      () => latest.current.getLevel(),
    )
    animation.current = created
    return () => created.destroy()
  }, [])

  useEffect(() => animation.current?.change(shape), [shape])

  useEffect(() => {
    if (shake) animation.current?.shake()
  }, [shake])

  return (
    <svg
      ref={svg}
      viewBox="-60 -60 120 120"
      aria-hidden="true"
      className={cn("size-30 overflow-visible", className)}
    >
      <defs>
        <linearGradient
          id={gradient}
          x1="0"
          y1="-48"
          x2="0"
          y2="48"
          gradientUnits="userSpaceOnUse"
        >
          <stop offset="0" stopColor="var(--aoi-icon-top)" />
          <stop offset="1" stopColor="var(--aoi-icon-bottom)" />
        </linearGradient>
      </defs>
      <g
        fill="none"
        stroke={`url(#${gradient})`}
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        {/* Filled, so that the page passes behind the circle. */}
        <path
          data-ring
          d="M0 -46.75A46.75 46.75 0 0 1 0 46.75A46.75 46.75 0 0 1 0 -46.75"
          pathLength="1"
          strokeWidth="2.5"
          className="fill-background"
        />
        {BARS.map((i) => (
          <path key={i} data-bar={i} />
        ))}
      </g>
    </svg>
  )
}
