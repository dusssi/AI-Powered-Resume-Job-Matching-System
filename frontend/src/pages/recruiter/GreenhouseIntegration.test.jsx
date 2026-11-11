import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import GreenhouseIntegration from "./GreenhouseIntegration"

vi.mock("../../services/greenhouseService", () => ({
  getGreenhouseStatus: vi.fn(),
  syncGreenhouseEntity: vi.fn(),
}))

import { getGreenhouseStatus, syncGreenhouseEntity } from "../../services/greenhouseService"

const configuredStatus = {
  configured: true,
  connection_state: "configured_unverified",
  authorizing_user_configured: true,
  mapping_counts: { jobs: 2, candidates: 4, applications: 3 },
  required_permissions: ["Site Admin authorizing user", "Read access to jobs and applications"],
  last_syncs: {},
}

describe("GreenhouseIntegration", () => {
  beforeEach(() => {
    vi.clearAllMocks()
    getGreenhouseStatus.mockResolvedValue(configuredStatus)
  })

  it("shows connection state, mapping counts and required permissions", async () => {
    render(<GreenhouseIntegration />)
    expect(await screen.findByText(/credentials configured/i)).toBeInTheDocument()
    expect(screen.getByText("4")).toBeInTheDocument()
    expect(screen.getByText("Site Admin authorizing user")).toBeInTheDocument()
  })

  it("runs a selected read-only sync and refreshes status", async () => {
    syncGreenhouseEntity.mockResolvedValue({
      status: "succeeded", items_created: 1, items_updated: 2, items_skipped: 0,
    })
    render(<GreenhouseIntegration />)
    fireEvent.click(await screen.findByRole("button", { name: "Sync jobs" }))
    await waitFor(() => expect(syncGreenhouseEntity).toHaveBeenCalledWith("jobs"))
    expect(await screen.findByRole("status")).toHaveTextContent(/1 created, 2 updated/i)
    expect(getGreenhouseStatus).toHaveBeenCalledTimes(2)
  })

  it("disables sync actions when credentials are absent", async () => {
    getGreenhouseStatus.mockResolvedValue({
      ...configuredStatus, configured: false, connection_state: "not_configured",
    })
    render(<GreenhouseIntegration />)
    expect(await screen.findByRole("button", { name: "Sync jobs" })).toBeDisabled()
  })

  it("does not expose an external-write action", async () => {
    render(<GreenhouseIntegration />)
    await screen.findByText(/external candidate export/i)
    expect(screen.queryByRole("button", { name: /export/i })).not.toBeInTheDocument()
  })
})
