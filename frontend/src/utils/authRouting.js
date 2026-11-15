/**
 * Role routing rules shared by login, registration, guards and the navbar.
 *
 * Keeping this in one module prevents the three different redirect rules that
 * previously existed (login -> /upload-resume, guard -> "/", navbar -> role
 * branch) from drifting apart.
 */
export const ROLE_CANDIDATE = "candidate"
export const ROLE_RECRUITER = "recruiter"

export const ROLE_HOME = {
  [ROLE_CANDIDATE]: "/dashboard",
  [ROLE_RECRUITER]: "/recruiter",
}

export const ROLE_LABEL = {
  [ROLE_CANDIDATE]: "Candidate",
  [ROLE_RECRUITER]: "Recruiter",
}

export function homeForRole(role) {
  return ROLE_HOME[role] || ROLE_HOME[ROLE_CANDIDATE]
}

export function roleLabel(role) {
  return ROLE_LABEL[role] || "Member"
}

/** Whether a path belongs to the given role's area (shared pages allowed). */
export function pathAllowedForRole(path, role) {
  if (typeof path !== "string" || !path.startsWith("/")) return false
  if (path === "/settings") return true
  if (role === ROLE_RECRUITER) return path.startsWith("/recruiter")
  if (role === ROLE_CANDIDATE) return !path.startsWith("/recruiter")
  return false
}

/**
 * Where to send the user after a successful sign-in: the page they were
 * blocked from, else their role home.
 */
export function resolvePostLoginPath({ requestedPath, role }) {
  return pathAllowedForRole(requestedPath, role)
    ? requestedPath
    : homeForRole(role)
}
