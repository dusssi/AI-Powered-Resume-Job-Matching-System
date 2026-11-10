import { render, screen } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { useAuth } from "../../context/authContext"
import AppShell from "./AppShell"

vi.mock("../../context/authContext", () => ({ useAuth: vi.fn() }))

describe("AppShell", () => {
  beforeEach(() => vi.clearAllMocks())
  it("renders candidate workspace navigation on candidate routes", () => {
    useAuth.mockReturnValue({ user: { role: "candidate" } })
    render(<MemoryRouter initialEntries={["/dashboard"]}><AppShell><h1>Dashboard content</h1></AppShell></MemoryRouter>)
    expect(screen.getByRole("heading", { name: "Dashboard content" })).toBeInTheDocument()
    expect(screen.getAllByRole("navigation", { name: "Candidate workspace" }).length).toBeGreaterThan(0)
    expect(screen.getAllByRole("link", { name: "Resume AI Lab" }).length).toBeGreaterThan(0)
  })
  it("renders recruiter navigation only on recruiter routes", () => {
    useAuth.mockReturnValue({ user: { role: "recruiter" } })
    render(<MemoryRouter initialEntries={["/recruiter"]}><AppShell><h1>Recruiter content</h1></AppShell></MemoryRouter>)
    expect(screen.getAllByRole("navigation", { name: "Recruiter workspace" }).length).toBeGreaterThan(0)
    expect(screen.queryByRole("navigation", { name: "Candidate workspace" })).not.toBeInTheDocument()
  })
  it("does not render a workspace sidebar on public routes", () => {
    useAuth.mockReturnValue({ user: { role: "candidate" } })
    render(<MemoryRouter initialEntries={["/login"]}><AppShell><h1>Login</h1></AppShell></MemoryRouter>)
    expect(screen.queryByRole("navigation", { name: "Candidate workspace" })).not.toBeInTheDocument()
  })
})
