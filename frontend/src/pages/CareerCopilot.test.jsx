import { act, fireEvent, render, screen } from "@testing-library/react"
import { beforeEach, describe, expect, it, vi } from "vitest"
import CareerCopilot from "./CareerCopilot"
import {
  createCopilotConversation,
  getCopilotConversation,
  getCopilotConversations,
  sendCopilotMessage,
} from "../services/api"

vi.mock("../services/api", () => ({
  createCopilotConversation: vi.fn(),
  deleteCopilotConversation: vi.fn(),
  getCopilotConversation: vi.fn(),
  getCopilotConversations: vi.fn(),
  sendCopilotMessage: vi.fn(),
}))

beforeEach(() => {
  vi.clearAllMocks()
  getCopilotConversations.mockResolvedValue([])
  getCopilotConversation.mockResolvedValue({ messages: [] })
  createCopilotConversation.mockResolvedValue({
    id: 21,
    title: "Resume summary",
    created_at: "2026-10-20T12:00:00",
    updated_at: "2026-10-20T12:00:00",
  })
})

describe("Career Copilot", () => {
  it("creates and sends a candidate message with loading feedback", async () => {
    let resolveChat
    sendCopilotMessage.mockReturnValue(new Promise((resolve) => { resolveChat = resolve }))
    render(<CareerCopilot />)
    fireEvent.change(await screen.findByLabelText("Message Career Copilot"), {
      target: { value: "Summarize my resume" },
    })
    fireEvent.click(screen.getByRole("button", { name: "Send" }))
    expect(await screen.findByText("Career Copilot is thinking...")).toBeTruthy()
    expect(sendCopilotMessage).toHaveBeenCalledWith(21, "Summarize my resume")
    await act(async () => resolveChat({
      conversation_id: 21,
      message: {
        id: 3,
        role: "assistant",
        content: "Your resume highlights Python.",
        context_sources: [{ tool: "get_resume_summary", filename: "resume.pdf" }],
        created_at: "2026-10-20T12:00:01",
      },
    }))
    expect(await screen.findByText("Your resume highlights Python.")).toBeTruthy()
    expect(createCopilotConversation).toHaveBeenCalledWith("Summarize my resume")
    expect(sendCopilotMessage).toHaveBeenCalledWith(21, "Summarize my resume")
    expect(await screen.findByText(/Sources used/)).toBeTruthy()
  })

  it("wraps long unbroken message content rather than clipping it", async () => {
    const longMessage = "x".repeat(300)
    getCopilotConversations.mockResolvedValue([{ id: 4, title: "Saved conversation" }])
    getCopilotConversation.mockResolvedValue({
      messages: [{ id: 5, role: "assistant", content: longMessage, context_sources: [] }],
    })

    render(<CareerCopilot />)
    expect((await screen.findByText(longMessage)).className).toContain("break-words")
  })

  it("explains missing provider configuration instead of showing an empty chat", async () => {
    sendCopilotMessage.mockRejectedValue(
      new Error("Career Copilot model provider is not configured."),
    )
    render(<CareerCopilot />)
    fireEvent.change(await screen.findByLabelText("Message Career Copilot"), {
      target: { value: "Help me prepare" },
    })
    fireEvent.click(screen.getByRole("button", { name: "Send" }))
    expect(await screen.findByText("Copilot is not configured")).toBeTruthy()
    expect(screen.getByText(/OpenRouter API key and model/)).toBeTruthy()
  })
})
