import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"
import { AuthProvider } from "../context/AuthProvider"
import LearningPage from "./Learning"
import * as learningProgress from "../services/learningProgressService"

vi.mock("../services/learningProgressService", () => ({
  listLearningItems: vi.fn(),
  saveLearningItem: vi.fn(),
  updateLearningItemStatus: vi.fn(),
  deleteLearningItem: vi.fn(),
}))

const dockerItem = {
  id: 1,
  user_id: 1,
  skill: "docker",
  normalized_skill: "docker",
  resource_key: "docker",
  resource_title: "Docker documentation",
  resource_provider: "Docker",
  resource_url: "https://docs.docker.com/",
  resource_type: "documentation",
  status: "saved",
  created_at: "2026-10-01T00:00:00Z",
  updated_at: "2026-10-01T00:00:00Z",
}

const reactItem = {
  ...dockerItem,
  id: 2,
  skill: "react",
  normalized_skill: "react",
  resource_title: "React documentation",
  resource_provider: "React",
  resource_url: "https://react.dev/",
  resource_type: "documentation",
  status: "started",
}

function renderLearning() {
  return render(
    <MemoryRouter>
      <AuthProvider>
        <LearningPage />
      </AuthProvider>
    </MemoryRouter>
  )
}

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
})

describe("Learning page", () => {
  it("lists saved resources with their status and link", async () => {
    learningProgress.listLearningItems.mockResolvedValueOnce({
      user_id: 1,
      item_count: 2,
      items: [dockerItem, reactItem],
    })

    renderLearning()

    expect(await screen.findByText("Docker documentation")).toBeTruthy()
    expect(screen.getByText("React documentation")).toBeTruthy()
    expect(
      screen.getByRole("link", { name: "Docker documentation" }).getAttribute("href")
    ).toBe("https://docs.docker.com/")
    // The select value reflects the persisted status.
    expect(
      screen.getByLabelText("Update learning status for docker").value
    ).toBe("saved")
    expect(
      screen.getByLabelText("Update learning status for react").value
    ).toBe("started")
  })

  it("shows an empty state when nothing is saved", async () => {
    learningProgress.listLearningItems.mockResolvedValueOnce({
      user_id: 1,
      item_count: 0,
      items: [],
    })

    renderLearning()

    expect(
      await screen.findByText("No saved learning resources yet")
    ).toBeTruthy()
  })

  it("shows an error state with a retry control", async () => {
    learningProgress.listLearningItems.mockRejectedValueOnce(
      new Error("Unable to reach the server.")
    )

    renderLearning()

    expect(
      await screen.findByText("We couldn't load your learning progress.")
    ).toBeTruthy()
    expect(
      screen.getByRole("button", { name: "Try again" })
    ).toBeTruthy()
  })

  it("updates an item status through the API", async () => {
    learningProgress.listLearningItems.mockResolvedValueOnce({
      user_id: 1,
      item_count: 1,
      items: [dockerItem],
    })
    learningProgress.updateLearningItemStatus.mockResolvedValueOnce({
      ...dockerItem,
      status: "started",
    })

    renderLearning()
    await screen.findByText("Docker documentation")

    fireEvent.change(
      screen.getByLabelText("Update learning status for docker"),
      { target: { value: "started" } }
    )

    await waitFor(() =>
      expect(learningProgress.updateLearningItemStatus).toHaveBeenCalledWith(1, "started")
    )
    expect(
      screen.getByLabelText("Update learning status for docker").value
    ).toBe("started")
  })

  it("reverts the status and reports the error when the update fails", async () => {
    learningProgress.listLearningItems.mockResolvedValueOnce({
      user_id: 1,
      item_count: 1,
      items: [dockerItem],
    })
    learningProgress.updateLearningItemStatus.mockRejectedValueOnce(
      new Error("Could not update the learning status.")
    )

    renderLearning()
    await screen.findByText("Docker documentation")

    fireEvent.change(
      screen.getByLabelText("Update learning status for docker"),
      { target: { value: "started" } }
    )

    await waitFor(() =>
      expect(learningProgress.updateLearningItemStatus).toHaveBeenCalledWith(1, "started")
    )
    await waitFor(() =>
      expect(
        screen.getByLabelText("Update learning status for docker").value
      ).toBe("saved")
    )
    expect(screen.getByRole("alert").textContent).toMatch(
      "Could not update the learning status."
    )
  })

  it("removes an item through the API", async () => {
    learningProgress.listLearningItems.mockResolvedValueOnce({
      user_id: 1,
      item_count: 2,
      items: [dockerItem, reactItem],
    })
    learningProgress.deleteLearningItem.mockResolvedValueOnce(null)

    renderLearning()
    await screen.findByText("Docker documentation")

    fireEvent.click(screen.getAllByRole("button", { name: "Remove" })[0])

    await waitFor(() =>
      expect(learningProgress.deleteLearningItem).toHaveBeenCalledWith(1)
    )
    expect(screen.queryByText("Docker documentation")).toBeNull()
    expect(screen.getByText("React documentation")).toBeTruthy()
  })
})
