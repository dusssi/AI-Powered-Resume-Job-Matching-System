/**
 * PasswordInput: a password field with an accessible show/hide toggle.
 *
 * `aria-pressed` communicates the toggle state, the label changes with it, and
 * the button is a real <button> so it is reachable by keyboard.
 */
import { forwardRef, useState } from "react"
import { cn } from "../../utils/cn"

const EyeIcon = (
  <svg
    aria-hidden="true"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.7"
    strokeLinecap="round"
    strokeLinejoin="round"
    className="h-4 w-4"
  >
    <path d="M2.06 12.35a1 1 0 0 1 0-.7C3.66 7.6 7.5 5 12 5s8.34 2.6 9.94 6.65a1 1 0 0 1 0 .7C20.34 16.4 16.5 19 12 19s-8.34-2.6-9.94-6.65Z" />
    <circle cx="12" cy="12" r="3" />
  </svg>
)

const EyeOffIcon = (
  <svg
    aria-hidden="true"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.7"
    strokeLinecap="round"
    strokeLinejoin="round"
    className="h-4 w-4"
  >
    <path d="M10.73 5.08A10.4 10.4 0 0 1 12 5c4.5 0 8.34 2.6 9.94 6.65a1 1 0 0 1 0 .7 12.4 12.4 0 0 1-2.16 3.19" />
    <path d="M6.61 6.61A12.5 12.5 0 0 0 2.06 11.65a1 1 0 0 0 0 .7C3.66 16.4 7.5 19 12 19a10.4 10.4 0 0 0 4.24-.88" />
    <path d="M14.12 14.12a3 3 0 1 1-4.24-4.24" />
    <path d="m2 2 20 20" />
  </svg>
)

const PasswordInput = forwardRef(function PasswordInput(
  { invalid = false, className, ...rest },
  ref
) {
  const [visible, setVisible] = useState(false)

  return (
    <div className="relative">
      <input
        ref={ref}
        type={visible ? "text" : "password"}
        className={cn(
          "min-h-11 w-full rounded-(--radius-control) border bg-surface px-3 py-2.5 pr-12 text-sm text-ink-950",
          "transition-colors duration-150 placeholder:text-ink-400",
          "focus:outline-none focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600",
          invalid
            ? "border-rose-300 focus:border-rose-400"
            : "border-ink-300 hover:border-ink-400",
          className
        )}
        {...rest}
      />
      <button
        type="button"
        onClick={() => setVisible((current) => !current)}
        aria-pressed={visible}
        aria-label={visible ? "Hide password" : "Show password"}
        title={visible ? "Hide password" : "Show password"}
        className="absolute inset-y-0 right-0 flex w-11 items-center justify-center rounded-r-(--radius-control) text-ink-500 transition-colors duration-150 hover:text-ink-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
      >
        {visible ? EyeOffIcon : EyeIcon}
      </button>
    </div>
  )
})

export default PasswordInput
