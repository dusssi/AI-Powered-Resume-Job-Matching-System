/**
 * Dialog: a modal surface for focused reading.
 *
 * Renders in a portal so stacking contexts cannot clip it, traps Tab focus,
 * closes on Escape or backdrop press, locks page scroll while open, and
 * restores focus to the trigger on close.
 */
import { useEffect, useId, useRef } from "react"
import { createPortal } from "react-dom"
import { cn } from "../../utils/cn"

const FOCUSABLE =
  'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])'

export default function Dialog({
  open,
  onClose,
  title,
  subtitle,
  headerExtra,
  footer,
  children,
  className,
}) {
  const panelRef = useRef(null)
  const restoreFocusRef = useRef(null)
  const titleId = useId()

  useEffect(() => {
    if (!open) return undefined

    restoreFocusRef.current = document.activeElement
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = "hidden"

    const panel = panelRef.current
    const focusable = panel ? Array.from(panel.querySelectorAll(FOCUSABLE)) : []
    const firstFocusable = focusable[0]
    if (firstFocusable) firstFocusable.focus()
    else panel?.focus()

    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        event.stopPropagation()
        onClose?.()
        return
      }
      if (event.key !== "Tab") return
      const nodes = panel ? Array.from(panel.querySelectorAll(FOCUSABLE)) : []
      if (nodes.length === 0) {
        event.preventDefault()
        return
      }
      const first = nodes[0]
      const last = nodes[nodes.length - 1]
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault()
        last.focus()
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault()
        first.focus()
      }
    }

    document.addEventListener("keydown", handleKeyDown)
    return () => {
      document.removeEventListener("keydown", handleKeyDown)
      document.body.style.overflow = previousOverflow
      const restoreTo = restoreFocusRef.current
      if (restoreTo && typeof restoreTo.focus === "function") restoreTo.focus()
    }
  }, [open, onClose])

  if (!open) return null

  return createPortal(
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-ink-950/55 sm:items-center sm:p-6"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose?.()
      }}
    >
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        className={cn(
          "flex max-h-[92vh] w-full flex-col overflow-hidden rounded-t-2xl bg-surface shadow-2xl",
          "border border-ink-200/80 sm:max-w-2xl sm:rounded-2xl",
          className
        )}
        style={{ maxHeight: "min(92vh, 92dvh)" }}
      >
        <header className="flex items-start justify-between gap-3 border-b border-ink-200/80 px-4 py-4 sm:gap-4 sm:px-6 sm:py-5">
          <div className="min-w-0">
            <h2
              id={titleId}
              className="truncate text-lg font-semibold text-ink-950"
            >
              {title}
            </h2>
            {subtitle ? (
              <p className="mt-1 text-sm text-ink-600">{subtitle}</p>
            ) : null}
            {headerExtra ? <div className="mt-3">{headerExtra}</div> : null}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close dialog"
            className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-lg text-ink-500 transition-colors hover:bg-ink-100 hover:text-ink-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
          >
            <svg
              aria-hidden="true"
              viewBox="0 0 20 20"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.6"
              strokeLinecap="round"
              className="h-4 w-4"
            >
              <path d="M5 5l10 10M15 5L5 15" />
            </svg>
          </button>
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto px-4 py-4 sm:px-6 sm:py-5">{children}</div>

        {footer ? (
          <footer className="border-t border-ink-200/80 bg-canvas px-4 py-4 sm:px-6">
            {footer}
          </footer>
        ) : null}
      </div>
    </div>,
    document.body
  )
}
