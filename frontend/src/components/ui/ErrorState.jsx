/**
 * ErrorState: one consistent, accessible failure surface with a retry action.
 */
import { cn } from "../../utils/cn"
import Button from "./Button"

export default function ErrorState({
  title = "Something went wrong",
  message,
  onRetry,
  retryLabel = "Try again",
  retryLoading = false,
  className,
  inline = false,
}) {
  return (
    <div
      role="alert"
      className={cn(
        "rounded-(--radius-card) border border-rose-200 bg-rose-50 text-rose-900",
        inline ? "px-4 py-3 text-sm" : "px-6 py-8",
        className
      )}
    >
      <p className={cn("font-semibold", inline ? "text-sm" : "text-base")}>{title}</p>
      {message ? (
        <p className={cn("mt-1 text-rose-800", inline ? "text-sm" : "text-sm leading-6")}>
          {message}
        </p>
      ) : null}
      {onRetry ? (
        <Button
          variant="secondary"
          size="sm"
          className="mt-3"
          onClick={onRetry}
          loading={retryLoading}
        >
          {retryLabel}
        </Button>
      ) : null}
    </div>
  )
}
