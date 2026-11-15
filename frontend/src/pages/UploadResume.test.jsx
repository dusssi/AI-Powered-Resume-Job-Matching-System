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
        <Route path="/dashboard" element={<h1>Dashboard destination</h1>} />
      </Routes>
    </MemoryRouter>,
  )
}

beforeEach(() => vi.resetAllMocks())

describe("resume upload screen", () => {
  it("rejects unsupported selections before sending a request", () => {
    renderUpload()
    fireEvent.change(screen.getByLabelText("Choose a PDF or DOCX resume"), {
      target: { files: [new File(["not a pdf"], "notes.txt", { type: "text/plain" })] },
    })

    expect(screen.getByRole("alert").textContent).toMatch(/PDF or DOCX resume/)
    expect(uploadResume).not.toHaveBeenCalled()
  })

  it("allows the selected file to be removed and reselected", () => {
    renderUpload()
    const input = screen.getByLabelText("Choose a PDF or DOCX resume")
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
    fireEvent.change(screen.getByLabelText("Choose a PDF or DOCX resume"), {
      target: { files: [file] },
    })
    fireEvent.click(screen.getByRole("button", { name: "Upload & Find Jobs" }))

    expect(await screen.findByRole("heading", { name: "Dashboard destination" })).toBeTruthy()
    expect(uploadResume).toHaveBeenCalledWith(file)
  })

  it("accepts a DOCX resume", () => {
    renderUpload()
    const file = new File(
      ["docx bytes"],
      "resume.docx",
      { type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document" },
    )
    fireEvent.change(screen.getByLabelText("Choose a PDF or DOCX resume"), {
      target: { files: [file] },
    })

    expect(screen.getByText("resume.docx")).toBeTruthy()
    expect(screen.getByText(/DOCX ·/)).toBeTruthy()
  })
})
