/**
 * Button with consistent variants, sizes and states.
 *
 * The default variant is the brand primary action. `variant`
 * selects emphasis; `size` selects density; `loading` and
 * `disabled` both render a non-interactive control.
 */
import { cn } from "../../utils/cn"

const variants = {
  primary:
    "bg-brand-600 text-white shadow-sm hover:bg-brand-700 active:bg-brand-800",
  secondary:
    "bg-white text-ink-900 border border-ink-200 shadow-sm hover:bg-ink-50 active:bg-ink-100",
  ghost:
    "text-ink-700 hover:bg-ink-100 active:bg-ink-200",
  danger:
    "bg-rose-600 text-white shadow-sm hover:bg-rose-700 active:bg-rose-800",
  subtle:
    "bg-brand-50 text-brand-700 border border-brand-200 hover:bg-brand-100",
}

const sizes = {
  sm: "px-3 py-1.5 text-sm rounded-lg gap-1.5",
  md: "px-3.5 py-2 text-sm rounded-lg gap-2",
  lg: "px-4 py-2.5 text-sm rounded-lg gap-2",
}

export default function Button({
  children,
  variant = "primary",
  size = "md",
  loading = false,
  disabled = false,
  className,
  type = "button",
  ...rest
}) {
  const isDisabled = disabled || loading

  return (
    <button
      type={type}
      disabled={isDisabled}
      aria-busy={loading || undefined}
      className={cn(
        "inline-flex min-h-11 min-w-11 items-center justify-center font-medium transition-colors",
        "focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600",
        "disabled:pointer-events-none disabled:opacity-50",
        variants[variant] || variants.primary,
        sizes[size] || sizes.md,
        className
      )}
      {...rest}
    >
      {loading && (
        <span
          aria-hidden="true"
          className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-t-transparent"
        />
      )}
      {children}
    </button>
  )
}
