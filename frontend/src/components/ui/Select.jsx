import { forwardRef } from "react"
import { cn } from "../../utils/cn"

const Select = forwardRef(function Select(
  { invalid = false, className, children, ...rest },
  ref
) {
  return (
    <select
      ref={ref}
      aria-invalid={invalid || undefined}
      className={cn(
        "w-full appearance-none rounded-lg border bg-white px-3 py-2 pr-8 text-sm text-ink-900",
        "transition-colors",
        "focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/30",
        invalid
          ? "border-rose-300 focus:border-rose-500 focus:ring-rose-500/30"
          : "border-ink-300 hover:border-ink-400",
        "disabled:cursor-not-allowed disabled:bg-ink-50 disabled:text-ink-500",
        // Decorative arrow lives in a named utility so merging cannot confuse it
        // with the surface colour utility above.
        "select-chevron",
        className
      )}
      {...rest}
    >
      {children}
    </select>
  )
})

export default Select
