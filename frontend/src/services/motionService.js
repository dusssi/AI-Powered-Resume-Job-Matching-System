/**
 * Animation-preference storage and system reduced-motion detection.
 *
 * One preference governs the whole app. It is stored under a single key and
 * mirrored onto <html data-motion="…"> so plain CSS (and non-React code) can
 * react without prop drilling.
 */
export const MOTION_STORAGE_KEY = "ui_motion_preference"

export const MOTION_SYSTEM = "system"
export const MOTION_ON = "on"
export const MOTION_OFF = "off"

export const REDUCED_MOTION_QUERY = "(prefers-reduced-motion: reduce)"

const VALID_PREFERENCES = [MOTION_SYSTEM, MOTION_ON, MOTION_OFF]

export function readMotionPreference() {
  try {
    const stored = localStorage.getItem(MOTION_STORAGE_KEY)
    return VALID_PREFERENCES.includes(stored) ? stored : MOTION_SYSTEM
  } catch {
    // Private-mode or blocked storage: fall back to the system default.
    return MOTION_SYSTEM
  }
}

export function storeMotionPreference(preference) {
  const next = VALID_PREFERENCES.includes(preference) ? preference : MOTION_SYSTEM
  try {
    localStorage.setItem(MOTION_STORAGE_KEY, next)
  } catch {
    // Storage is unavailable; the in-memory preference still applies.
  }
  return next
}

export function systemPrefersReducedMotion() {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return false
  }
  return window.matchMedia(REDUCED_MOTION_QUERY).matches
}

export function subscribeToSystemMotion(listener) {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return () => {}
  }
  const query = window.matchMedia(REDUCED_MOTION_QUERY)
  const handler = (event) => listener(event.matches)
  if (typeof query.addEventListener === "function") {
    query.addEventListener("change", handler)
    return () => query.removeEventListener("change", handler)
  }
  // Safari < 14
  query.addListener(handler)
  return () => query.removeListener(handler)
}

/**
 * The effective state written to the DOM.
 *
 * The operating system always wins when it asks for reduced motion: a stored
 * "on" preference can never override an accessibility request.
 */
export function resolveMotionState(preference, systemReduced) {
  if (systemReduced) return MOTION_OFF
  return preference === MOTION_OFF ? MOTION_OFF : MOTION_ON
}

export function applyMotionState(state) {
  if (typeof document === "undefined") return
  document.documentElement.setAttribute("data-motion", state)
}
