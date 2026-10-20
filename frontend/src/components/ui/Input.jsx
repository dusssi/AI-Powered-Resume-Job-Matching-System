/**
 * Text input with a consistent border, radius and focus
 * ring. Invalid state is communicated through
 * aria-invalid plus a rose border.
 */
import { forwardRef } from "react"
import { cn } from "../../utils/cn"

const Input = forwardRef(function Input(
  { invalid = false, className, ...rest },
  ref
) {
  return (
    <input
      ref={ref}
      aria-invalid={invalid || undefined}
      className={cn(
        "w-full rounded-lg border bg-white px-3 py-2 text-sm text-ink-900",
        "placeholder:text-ink-400",
        "transition-colors",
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

export default Input
