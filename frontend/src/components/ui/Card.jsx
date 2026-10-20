/**
 * Card: a white surface with a hairline border and soft,
 * restrained shadow. Sections and widgets use it as the
 * primary container.
 */
import { cn } from "../../utils/cn"

export default function Card({ children, className, ...rest }) {
  return (
    <section
      className={cn(
        "rounded-xl border border-ink-200/80 bg-surface shadow-[0_1px_2px_rgba(15,23,42,0.04)]",
        className
      )}
      {...rest}
    >
      {children}
    </section>
  )
}
