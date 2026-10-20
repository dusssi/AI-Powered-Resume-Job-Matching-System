import { forwardRef } from "react"
import { cn } from "../../utils/cn"

const Textarea = forwardRef(function Textarea(
  { invalid = false, className, rows = 4, ...rest },
  ref
) {
  return (
    <textarea
      ref={ref}
      rows={rows}
      aria-invalid={invalid || undefined}
      className={cn(
        "w-full resize-y rounded-lg border bg-white px-3 py-2 text-sm text-ink-900",
        "placeholder:text-ink-400 transition-colors",
        "focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/30",
        invalid
          ? "border-rose-300 focus:border-rose-500 focus:ring-rose-500/30"
          : "border-ink-300 hover:border-ink-400",
        "disabled:cursor-not-allowed disabled:bg-ink-50 disabled:text-ink-500",
        className
      )}
      {...rest}
    />
  )
})

export default Textarea
