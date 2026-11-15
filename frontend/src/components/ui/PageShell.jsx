/**
 * PageShell: the one page frame used by feature screens.
 *
 * Replaces the per-page padding/max-width ladders (px-4/sm:px-6/lg:px-8,
 * max-w-3xl…7xl, min-h-screen vs calc(100vh-64px)) with a single rhythm.
 */
import { cn } from "../../utils/cn"

const WIDTHS = {
  "2xl": "max-w-2xl",
  "3xl": "max-w-3xl",
  "5xl": "max-w-5xl",
  "6xl": "max-w-6xl",
  "7xl": "max-w-7xl",
}

export default function PageShell({
  eyebrow,
  title,
  description,
  actions,
  children,
  width = "6xl",
  className,
  bodyClassName,
  id,
}) {
  const hasHeader = Boolean(eyebrow || title || description || actions)

  return (
    <main
      id={id}
      className={cn("min-h-[60vh] bg-canvas px-4 py-8 sm:px-6 sm:py-10 lg:px-8", className)}
    >
      <div className={cn("mx-auto w-full", WIDTHS[width] || WIDTHS["6xl"])}>
        {hasHeader ? (
          <header className="animate-rise motion-reduce:animate-none">
            {eyebrow ? (
              <p className="text-xs font-semibold uppercase tracking-[0.14em] text-brand-700">
                {eyebrow}
              </p>
            ) : null}
            {title ? (
              <h1 className="mt-2 text-2xl font-semibold tracking-tight text-ink-950 sm:text-3xl">
                {title}
              </h1>
            ) : null}
            {description ? (
              <p className="mt-2 max-w-2xl text-sm leading-6 text-ink-600 sm:text-base">
                {description}
              </p>
            ) : null}
            {actions ? (
              <div className="mt-5 flex flex-wrap items-center gap-2">{actions}</div>
            ) : null}
          </header>
        ) : null}
        <div className={cn(hasHeader ? "mt-6 sm:mt-8" : "", bodyClassName)}>
          {children}
        </div>
      </div>
    </main>
  )
}
