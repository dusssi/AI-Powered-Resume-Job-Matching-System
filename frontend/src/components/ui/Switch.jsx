/**
 * Switch: an on/off control for a single preference.
 *
 * Uses role="switch" with aria-checked so screen readers announce state, and
 * keeps the knob transition short enough to stay unobtrusive.
 */
import { useId } from "react"
import { cn } from "../../utils/cn"

export default function Switch({
  checked = false,
  onChange,
  label,
  description,
  disabled = false,
  className,
  id,
}) {
  const generatedId = useId()
  const switchId = id || `switch-${generatedId}`
  const descriptionId = description ? `${switchId}-description` : undefined

  return (
    <div className={cn("flex items-start justify-between gap-4", className)}>
      <div className="min-w-0">
        <label
          htmlFor={switchId}
          className="block text-sm font-medium text-ink-900"
        >
          {label}
        </label>
        {description ? (
          <p id={descriptionId} className="mt-1 text-sm text-ink-600">
            {description}
          </p>
        ) : null}
      </div>
      <button
        id={switchId}
        type="button"
        role="switch"
        aria-checked={checked}
        aria-describedby={descriptionId}
        disabled={disabled}
        onClick={() => onChange?.(!checked)}
        className={cn(
          "inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-full",
          "focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600",
          "disabled:cursor-not-allowed disabled:opacity-50"
        )}
      >
        <span
          aria-hidden="true"
          className={cn(
            "inline-flex h-6 w-11 items-center rounded-full border transition-colors duration-200",
            checked ? "border-brand-700 bg-brand-600" : "border-ink-300 bg-ink-200"
          )}
        >
          <span
            className={cn(
              "ml-0.5 inline-block h-5 w-5 rounded-full bg-white shadow-sm transition-transform duration-200 ease-out",
              checked ? "translate-x-5" : "translate-x-0"
            )}
          />
        </span>
      </button>
    </div>
  )
}
