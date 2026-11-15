import { createContext, useContext } from "react"

export const MotionContext = createContext(null)

export function useMotion() {
  const value = useContext(MotionContext)
  if (!value) {
    throw new Error("useMotion must be used within a MotionProvider")
  }
  return value
}
