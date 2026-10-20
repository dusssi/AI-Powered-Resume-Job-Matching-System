/**
 * Badge: a small, low-emphasis status or category label.
 * `tone` maps to accessible semantic colours.
 */
import { cn } from "../../utils/cn"

const tones = {
  neutral: "bg-ink-100 text-ink-700 border-ink-200",
  brand: "bg-brand-50 text-brand-700 border-brand-200",
  success: "bg-emerald-50 text-emerald-700 border-emerald-200",
  warning: "bg-amber-50 text-amber-800 border-amber-200",
  danger: "bg-rose-50 text-rose-700 border-rose-200",
  info: "bg-sky-50 text-sky-700 border-sky-200",
}

export default function Badge({
  children,
  tone = "neutral",
  className,
  ...rest
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium",
        tones[tone] || tones.neutral,
        className
      )}
      {...rest}
    >
      {children}
    </span>
  )
}
