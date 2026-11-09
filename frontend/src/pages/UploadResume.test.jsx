import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import UploadResume from "./UploadResume"
import { uploadResume } from "../services/api"

vi.mock("../services/api", () => ({ uploadResume: vi.fn() }))

function renderUpload() {
  return render(
    <MemoryRouter initialEntries={["/upload-resume"]}>
      <Routes>
        <Route path="/upload-resume" element={<UploadResume />} />
        <Route path="/resume-evidence/:resumeId" element={<h1>Resume evidence review</h1>} />
      </Routes>
    </MemoryRouter>,
  )
}

beforeEach(() => vi.resetAllMocks())

describe("resume upload screen", () => {
  it("rejects non-PDF selections before sending a request", () => {
    renderUpload()
    fireEvent.change(screen.getByLabelText("Choose a PDF resume"), {
      target: { files: [new File(["not a pdf"], "notes.txt", { type: "text/plain" })] },
    })

    expect(screen.getByRole("alert").textContent).toMatch(/PDF resume/)
    expect(uploadResume).not.toHaveBeenCalled()
  })

  it("allows the selected file to be removed and reselected", () => {
    renderUpload()
    const input = screen.getByLabelText("Choose a PDF resume")
    const file = new File(["%PDF-1.7"], "resume.pdf", { type: "application/pdf" })
    fireEvent.change(input, { target: { files: [file] } })
    expect(screen.getByText("resume.pdf")).toBeTruthy()

    fireEvent.click(screen.getByRole("button", { name: "Remove" }))
    expect(screen.queryByText("resume.pdf")).toBeNull()
    expect(input.value).toBe("")
  })

  it("navigates only after the API confirms an uploaded resume ID", async () => {
    uploadResume.mockResolvedValueOnce({ resume_id: 27 })
    renderUpload()
    const file = new File(["%PDF-1.7"], "resume.pdf", { type: "application/pdf" })
    fireEvent.change(screen.getByLabelText("Choose a PDF resume"), {
      target: { files: [file] },
    })
    fireEvent.click(screen.getByRole("button", { name: "Upload & Find Jobs" }))

    expect(await screen.findByRole("heading", { name: "Resume evidence review" })).toBeTruthy()
    expect(uploadResume).toHaveBeenCalledWith(file)
  })
})
