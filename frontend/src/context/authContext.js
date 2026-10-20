import { createContext, useContext } from "react"

// The auth context object and the hook that reads it live
// in this non-component module so that component files stay
// limited to component exports (fast-refresh friendly).
export const AuthContext = createContext(null)

export function useAuth() {
  const context = useContext(AuthContext)

  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider")
  }

  return context
}
