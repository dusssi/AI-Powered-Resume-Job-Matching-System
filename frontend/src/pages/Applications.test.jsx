import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"

import Applications from "./Applications"
import * as api from "../services/api"

vi.mock("../services/api", () => ({
  createApplication: vi.fn(),
  getAvailableJobs: vi.fn(),
  getMyApplications: vi.fn(),
  updateMyApplication: vi.fn(),
}))

beforeEach(() => {
  vi.resetAllMocks()
  api.getMyApplications.mockResolvedValue([])
  api.getAvailableJobs.mockResolvedValue([
    { id: 4, title: "Backend Engineer", company: "Example Co", location: "Remote" },
  ])
})

describe("Applications page", () => {
  it("loads available jobs and submits a candidate application", async () => {
    api.createApplication.mockResolvedValue({ id: 10, status: "submitted" })
    render(<Applications />)

    expect(await screen.findByText("Backend Engineer")).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Apply" }))
    await waitFor(() => {
      expect(api.createApplication).toHaveBeenCalledWith({
        job_posting_id: 4,
        action: "apply",
      })
    })
    expect(api.getMyApplications).toHaveBeenCalledTimes(2)
  })

  it("shows loading failures and does not hide application errors", async () => {
    api.getMyApplications.mockRejectedValueOnce(new Error("Applications unavailable."))
    render(<Applications />)
    expect(await screen.findByRole("alert")).toBeTruthy()
    expect(screen.getByText("Applications unavailable.")).toBeTruthy()
  })
})

it('counts application overview from server status values', async () => {
  api.getMyApplications.mockResolvedValue([
    {id:1,job_title:'First',status:'submitted'},
    {id:2,job_title:'Second',status:'interview'},
    {id:3,job_title:'Third',status:'saved'},
  ])
  render(<Applications />)
  await screen.findByText('First')
  const overview=screen.getByLabelText('Application overview')
  expect([...overview.querySelectorAll('dd')].map(item=>item.textContent)).toEqual(['3','1','1','1'])
})
