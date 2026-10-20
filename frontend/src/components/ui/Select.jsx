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
        "bg-[url('data:image/svg+xml;charset=utf-8,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 width=%2212%22 height=%2212%22 viewBox=%220 0 12 12%22%3E%3Cpath fill=%22%2364748b%22 d=%22M6 8.5 1.5 4h9z%22/%3E%3C/svg%3E')] bg-[position:right_0.75rem_center] bg-no-repeat",
        className
      )}
      {...rest}
    >
      {children}
    </select>
  )
})

export default Select
