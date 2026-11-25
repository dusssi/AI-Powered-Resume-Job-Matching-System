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
        "product-card rounded-2xl border border-ink-200/80 bg-surface shadow-[0_2px_4px_rgba(15,23,42,0.03),0_14px_32px_-28px_rgba(25,62,48,0.3)] transition-shadow duration-200",
        className
      )}
      {...rest}
    >
      {children}
    </section>
  )
}
