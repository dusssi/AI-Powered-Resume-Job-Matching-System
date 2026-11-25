import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { beforeEach, expect, it, vi } from "vitest"
import LearningExplorer from "./LearningExplorer"
import { discoverCourses, saveCourse, savePath } from "../services/courseCatalogService"

vi.mock("../services/courseCatalogService", () => ({ discoverCourses: vi.fn(), saveCourse: vi.fn(), savePath: vi.fn() }))
const course = { key: "python", title: "Python", provider: "Kaggle Learn", url: "https://www.kaggle.com/learn/python", skills: ["python"], type: "course", difficulty: "beginner", access_price: "free", certificate_price: "free", certification_type: "completion", duration_minutes: 300, relevance: "Matches your interests.", verified_on: "2026-11-23" }
beforeEach(() => { vi.resetAllMocks(); discoverCourses.mockResolvedValue({ recommendations: [course], missing_skills: [], paths: [{ key: "python", title: "Python developer", resource_keys: ["python"] }] }) })
it("submits independent filters and saves the catalog identity", async () => {
  const onSaved = vi.fn()
  render(<LearningExplorer onSaved={onSaved} />)
  fireEvent.change(screen.getByLabelText("Learning interests"), { target: { value: "Python, AWS" } })
  fireEvent.change(screen.getByLabelText("Course access"), { target: { value: "free" } })
  fireEvent.change(screen.getByLabelText("Certificate cost"), { target: { value: "paid" } })
  fireEvent.click(screen.getByRole("button", { name: "Find learning resources" }))
  await screen.findByRole("link", { name: "Python" })
  expect(discoverCourses).toHaveBeenCalledWith({ skills: ["Python", "AWS"], access_price: "free", certificate_price: "paid" })
  fireEvent.click(screen.getByRole("button", { name: "Save to roadmap" }))
  await waitFor(() => expect(onSaved).toHaveBeenCalledOnce())
  expect(saveCourse).toHaveBeenCalledWith(course)
  fireEvent.click(screen.getByRole("button", { name: /Save Python developer path/ }))
  await waitFor(() => expect(savePath).toHaveBeenCalledWith("python"))
})
it("reports failed discovery without inventing results", async () => {
  discoverCourses.mockRejectedValue(new Error("Offline"))
  render(<LearningExplorer onSaved={() => {}} />)
  fireEvent.click(screen.getByRole("button", { name: "Find learning resources" }))
  expect((await screen.findByRole("alert")).textContent).toBe("Offline")
  expect(screen.queryByText("Save to roadmap")).toBeNull()
})
