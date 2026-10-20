import { beforeEach, describe, expect, it, vi } from "vitest"
import {
  deleteLearningItem,
  LearningProgressApiError,
  listLearningItems,
  saveLearningItem,
  updateLearningItemStatus,
} from "./learningProgressService"

function reply(body, status = 200) {
  return {
    status,
    ok: status >= 200 && status < 300,
    text: vi.fn().mockResolvedValue(body === undefined ? "" : JSON.stringify(body)),
  }
}

let fetchMock

beforeEach(() => {
  localStorage.setItem("access_token", "test-jwt")
  fetchMock = vi.fn().mockResolvedValue(reply({ id: 1 }))
  vi.stubGlobal("fetch", fetchMock)
})

describe("learning progress API client", () => {
  it("lists saved items with the stored token", async () => {
    await listLearningItems()

    expect(fetchMock.mock.calls[0][0]).toBe("/api/learning/items")
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBe("Bearer test-jwt")
  })

  it("saves a skill with the default status omitted", async () => {
    await saveLearningItem("docker")

    expect(fetchMock.mock.calls[0][0]).toBe("/api/learning/items")
    expect(fetchMock.mock.calls[0][1].method).toBe("POST")
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ skill: "docker" })
  })

  it("saves a skill with an explicit status", async () => {
    await saveLearningItem("docker", "planned")

    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      skill: "docker",
      status: "planned",
    })
  })

  it("updates an item status with PATCH", async () => {
    await updateLearningItemStatus(3, "started")

    expect(fetchMock.mock.calls[0][0]).toBe("/api/learning/items/3")
    expect(fetchMock.mock.calls[0][1].method).toBe("PATCH")
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ status: "started" })
  })

  it("deletes an item and resolves null on a 204", async () => {
    fetchMock.mockResolvedValueOnce(reply("", 204))

    await expect(deleteLearningItem(3)).resolves.toBe(null)
    expect(fetchMock.mock.calls[0][1].method).toBe("DELETE")
  })

  it("rejects before any request when signed out", async () => {
    localStorage.removeItem("access_token")

    await expect(listLearningItems()).rejects.toThrow(
      "Please sign in to manage your learning progress."
    )
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it("reports network failures with a readable message", async () => {
    fetchMock.mockRejectedValueOnce(new TypeError("Failed to fetch"))

    await expect(listLearningItems()).rejects.toThrow(
      "Unable to reach the server"
    )
  })

  it("surfaces the server detail message on failure", async () => {
    fetchMock.mockResolvedValueOnce(
      reply({ detail: "No curated learning resource is available for this skill, so it cannot be saved." }, 404)
    )

    await expect(saveLearningItem("unknown-skill")).rejects.toThrow(
      "No curated learning resource is available"
    )
  })

  it("clears the session and signals expiry on a 401", async () => {
    localStorage.setItem("user", JSON.stringify({ user_id: 7, role: "candidate" }))
    const onExpired = vi.fn()
    window.addEventListener("auth:session-expired", onExpired)
    fetchMock.mockResolvedValueOnce(reply("", 401))

    await expect(listLearningItems()).rejects.toBeInstanceOf(LearningProgressApiError)

    expect(localStorage.getItem("access_token")).toBe(null)
    expect(onExpired).toHaveBeenCalledTimes(1)
    window.removeEventListener("auth:session-expired", onExpired)
  })
})
