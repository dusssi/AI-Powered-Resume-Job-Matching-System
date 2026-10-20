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
  })

  return (
    <div className={className}>
      {label && (
        <label
          htmlFor={id}
          className="block text-sm font-medium text-ink-900"
        >
          {label}
          {required && (
            <span aria-hidden="true" className="ml-0.5 text-rose-600">
              *
            </span>
          )}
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
