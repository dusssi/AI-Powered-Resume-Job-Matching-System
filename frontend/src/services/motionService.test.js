import { beforeEach, describe, expect, it } from "vitest"
import {
  MOTION_OFF,
  MOTION_ON,
  MOTION_STORAGE_KEY,
  MOTION_SYSTEM,
  applyMotionState,
  readMotionPreference,
  resolveMotionState,
  storeMotionPreference,
} from "./motionService"

beforeEach(() => {
  localStorage.clear()
  document.documentElement.removeAttribute("data-motion")
})

describe("motion preference storage", () => {
  it("defaults to matching the system when nothing is stored", () => {
    expect(readMotionPreference()).toBe(MOTION_SYSTEM)
  })

  it("stores and reads back an explicit preference", () => {
    expect(storeMotionPreference(MOTION_OFF)).toBe(MOTION_OFF)
    expect(localStorage.getItem(MOTION_STORAGE_KEY)).toBe(MOTION_OFF)
    expect(readMotionPreference()).toBe(MOTION_OFF)
  })

  it("ignores unknown stored values", () => {
    localStorage.setItem(MOTION_STORAGE_KEY, "sometimes")
    expect(readMotionPreference()).toBe(MOTION_SYSTEM)
  })
})

describe("effective motion state", () => {
  it("honours the stored preference when the system has no request", () => {
    expect(resolveMotionState(MOTION_OFF, false)).toBe(MOTION_OFF)
    expect(resolveMotionState(MOTION_ON, false)).toBe(MOTION_ON)
    expect(resolveMotionState(MOTION_SYSTEM, false)).toBe(MOTION_ON)
  })

  it("never lets the in-app switch override the operating system", () => {
    expect(resolveMotionState(MOTION_ON, true)).toBe(MOTION_OFF)
    expect(resolveMotionState(MOTION_SYSTEM, true)).toBe(MOTION_OFF)
  })

  it("mirrors the state onto the document element", () => {
    applyMotionState(MOTION_OFF)
    expect(document.documentElement.getAttribute("data-motion")).toBe("off")
    applyMotionState(MOTION_ON)
    expect(document.documentElement.getAttribute("data-motion")).toBe("on")
  })
})
