/** Accessible indeterminate loading indicator. */
import { cn } from "../../utils/cn"

export default function Spinner({ label = "Loading", className }) {
  return (
    <span
      role="status"
      aria-label={label}
      className={cn(
        "inline-block h-5 w-5 animate-spin rounded-full border-2 border-ink-200 border-t-brand-600",
        className
      )}
    >
      <span className="sr-only">{label}</span>
    </span>
  )
}
