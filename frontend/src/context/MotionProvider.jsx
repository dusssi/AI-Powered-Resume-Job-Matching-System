/**
 * Central animation preference.
 *
 * Stored once (localStorage), applied once (<html data-motion="…">), and
 * consumed everywhere through context. The OS reduced-motion request always
 * wins; the in-app switch can only reduce motion further.
 */
import { useCallback, useEffect, useMemo, useState } from "react"
import { MotionContext } from "./motionContext"
import {
  MOTION_OFF,
  MOTION_ON,
  MOTION_SYSTEM,
  applyMotionState,
  readMotionPreference,
  resolveMotionState,
  storeMotionPreference,
  subscribeToSystemMotion,
  systemPrefersReducedMotion,
} from "../services/motionService"

export function MotionProvider({ children }) {
  const [preference, setPreferenceState] = useState(readMotionPreference)
  const [systemReduced, setSystemReduced] = useState(systemPrefersReducedMotion)

  useEffect(() => subscribeToSystemMotion(setSystemReduced), [])

  const motionState = resolveMotionState(preference, systemReduced)

  useEffect(() => {
    applyMotionState(motionState)
  }, [motionState])

  const setPreference = useCallback((next) => {
    setPreferenceState(storeMotionPreference(next))
  }, [])

  const value = useMemo(() => ({
    preference,
    setPreference,
    motionState,
    animationsEnabled: motionState === MOTION_ON,
    systemReducedMotion: systemReduced,
    systemOverride: systemReduced,
    options: [
      { value: MOTION_SYSTEM, label: "Match system" },
      { value: MOTION_ON, label: "Animations on" },
      { value: MOTION_OFF, label: "Animations off" },
    ],
  }), [preference, setPreference, motionState, systemReduced])

  return <MotionContext.Provider value={value}>{children}</MotionContext.Provider>
}

export default MotionProvider
