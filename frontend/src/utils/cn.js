/**
 * Merge conditional class names and resolve Tailwind utility conflicts.
 *
 * Falsy parts (false, null, undefined, "") are dropped, which is how callers
 * express conditional classes, then the remaining classes are merged as
 * Tailwind utilities so a later class replaces an earlier one in the same group
 * ("px-2" + "px-4" keeps only "px-4"). Classes from different groups or from
 * different variants ("p-2 sm:p-3", "hover:bg-x focus:bg-y") are all kept, so
 * responsive and state styles still stack.
 */
import { extendTailwindMerge } from "tailwind-merge"

/**
 * Theme-scaled tokens from `index.css` are not part of Tailwind's defaults, so
 * tailwind-merge cannot know that `shadow-raised` competes with `shadow-xs`.
 * Registering them keeps custom design tokens merging like built-ins; when a
 * token is added to `@theme`, add it here too.
 */
const mergeClasses = extendTailwindMerge({
  extend: {
    classGroups: {
      shadow: [{ shadow: ["card", "raised", "inset-hairline"] }],
      rounded: [{ rounded: ["control", "card", "panel"] }],
      animate: [{ animate: ["fade-in", "rise", "slide-in", "scale-in", "shimmer"] }],
    },
  },
})

export function cn(...parts) {
  return mergeClasses(parts.filter(Boolean).join(" "))
}
