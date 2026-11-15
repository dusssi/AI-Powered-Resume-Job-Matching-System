import { describe, expect, it } from "vitest"
import { cn } from "./cn"

describe("cn conditional classes", () => {
  it("joins plain class strings", () => {
    expect(cn("flex items-center", "gap-2")).toBe("flex items-center gap-2")
  })

  it("drops falsy parts so ternaries can inline", () => {
    const isActive = false
    expect(cn("px-3", isActive && "bg-brand-50", null, undefined, "", "py-1")).toBe(
      "px-3 py-1",
    )
  })

  it("returns an empty string when nothing is passed", () => {
    expect(cn()).toBe("")
    expect(cn(false, null, undefined)).toBe("")
  })

  it("accepts caller classNames as the final override", () => {
    expect(cn("rounded-control px-4 py-2", "px-6")).toBe("rounded-control py-2 px-6")
  })
})

describe("cn utility conflicts", () => {
  it("keeps only the last class of the same group", () => {
    expect(cn("px-2 py-1", "px-4")).toBe("py-1 px-4")
    expect(cn("text-sm", "text-lg")).toBe("text-lg")
    expect(cn("bg-brand-50 text-brand-800", "bg-ink-100")).toBe("text-brand-800 bg-ink-100")
  })

  it("resolves display conflicts, which plain concatenation could not", () => {
    // The historical bug: both classes reached the DOM and CSS order decided.
    expect(cn("inline-flex px-3", "hidden sm:inline-flex")).toBe("px-3 hidden sm:inline-flex")
  })

  it("keeps unrelated groups from the same string", () => {
    expect(cn("border border-ink-200", "border-rose-300")).toBe("border border-rose-300")
  })

  it("resolves conflicts inside custom theme tokens and arbitrary values", () => {
    expect(cn("rounded-(--radius-control)", "rounded-(--radius-panel)")).toBe(
      "rounded-(--radius-panel)",
    )
    expect(cn("w-[min(21rem,88vw)]", "w-full")).toBe("w-full")
  })

  it("knows the project's shadow, radius and animation tokens", () => {
    expect(cn("shadow-xs", "shadow-raised")).toBe("shadow-raised")
    expect(cn("shadow-raised", "shadow-card")).toBe("shadow-card")
    expect(cn("rounded-sm", "rounded-control")).toBe("rounded-control")
    expect(cn("animate-shimmer", "animate-spin")).toBe("animate-spin")
    expect(cn("animate-rise", "animate-slide-in")).toBe("animate-slide-in")
  })
})

describe("cn responsive variants", () => {
  it("keeps a base utility and a breakpoint override side by side", () => {
    expect(cn("p-2", "sm:p-4")).toBe("p-2 sm:p-4")
  })

  it("merges two utilities that use the same breakpoint", () => {
    expect(cn("sm:p-2 md:gap-1", "sm:p-4")).toBe("md:gap-1 sm:p-4")
  })

  it("does not merge across different breakpoints", () => {
    expect(cn("max-sm:hidden inline-flex")).toBe("max-sm:hidden inline-flex")
    expect(cn("md:p-4", "lg:p-6")).toBe("md:p-4 lg:p-6")
  })

  it("keeps responsive overrides of a conflicting group", () => {
    expect(cn("hidden items-center", "sm:flex")).toBe("hidden items-center sm:flex")
  })
})

describe("cn state variants", () => {
  it("merges two utilities that share a state variant", () => {
    expect(cn("hover:bg-ink-100", "hover:bg-brand-50")).toBe("hover:bg-brand-50")
    expect(cn("focus:ring-2", "focus:ring-4")).toBe("focus:ring-4")
  })

  it("keeps state utilities apart from their base utility and from each other", () => {
    expect(cn("border-ink-300 hover:border-ink-400 focus:outline-hidden")).toBe(
      "border-ink-300 hover:border-ink-400 focus:outline-hidden",
    )
  })

  it("handles stacked variants", () => {
    expect(cn("sm:hover:bg-ink-100 sm:hover:bg-brand-50")).toBe("sm:hover:bg-brand-50")
    expect(cn("disabled:opacity-50 dark:hover:bg-ink-800")).toBe(
      "disabled:opacity-50 dark:hover:bg-ink-800",
    )
  })
})
