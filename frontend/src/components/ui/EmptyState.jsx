/**
 * EmptyState: one consistent empty surface for every list and panel.
 */
import { cn } from "../../utils/cn"

export default function EmptyState({
  title,
  description,
  action,
  children,
  className,
  tone = "neutral",
}) {
  const tones = {
    neutral: "border-ink-200 bg-surface",
    quiet: "border-ink-200 border-dashed bg-ink-50",
    brand: "border-brand-200 bg-brand-50",
  }

  return (
    <section
      className={cn(
        "rounded-(--radius-card) border px-6 py-10 text-center shadow-card",
        tones[tone] || tones.neutral,
        className
      )}
    >
      {children ? <div className="mx-auto mb-4 w-fit">{children}</div> : null}
      <h2 className="text-base font-semibold text-ink-950 sm:text-lg">{title}</h2>
      {description ? (
        <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-ink-600">
          {description}
        </p>
      ) : null}
      {action ? <div className="mt-5 flex justify-center gap-2">{action}</div> : null}
    </section>
  )
}
