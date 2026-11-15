/**
 * Field: a labelled form-control wrapper.
 *
 * Renders a label, the wrapped control, and optional hint
 * and error text. The label is linked to the control with
 * htmlFor/id, and hint/error text is linked through
 * aria-describedby, so screen readers announce both.
 *
 * The single child control is cloned to receive the
 * generated id, describedby and invalid state.
 */
import { cloneElement, useId } from "react"
import { cn } from "../../utils/cn"

export default function Field({
  label,
  hint,
  error,
  required = false,
  children,
  className,
  ...rest
}) {
  const autoId = useId()
  const id = rest.id || autoId

  const hintId = hint && !error ? `${id}-hint` : undefined
  const errorId = error ? `${id}-error` : undefined
  const describedBy = [hintId, errorId].filter(Boolean).join(" ") || undefined

  const control = cloneElement(children, {
    id,
    "aria-describedby": describedBy,
    "aria-invalid": error ? true : undefined,
    // aria-required rather than required: the forms report their own inline
    // messages, so native validation bubbles would only interrupt them.
    "aria-required": required || undefined,
  })

  return (
    <div className={className}>
      {label && (
        <label
          htmlFor={id}
          className={cn(
            "block text-sm font-medium text-ink-900",
            // The marker is painted by CSS so the label's text stays exactly
            // the field name for assistive tech and label lookups; the
            // requirement itself is exposed through aria-required.
            required && "after:ml-0.5 after:text-rose-600 after:content-['*']",
          )}
        >
          {label}
        </label>
      )}

      <div className="mt-1.5">{control}</div>

      {hint && !error && (
        <p id={hintId} className="mt-1.5 text-xs text-ink-500">
          {hint}
        </p>
      )}

      {error && (
        <p
          id={errorId}
          role="alert"
          className="mt-1.5 text-xs font-medium text-rose-700"
        >
          {error}
        </p>
      )}
    </div>
  )
}
