import { act, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { beforeEach, describe, expect, it, vi } from "vitest"
import CareerCopilot from "./CareerCopilot"
import {
  createCopilotConversation,
  deleteCopilotConversation,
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
    const rendered = await screen.findByText(longMessage)
    expect(rendered.closest(".break-words")).toBeTruthy()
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

  it("drops a stale reply after the candidate switches conversations", async () => {
    const conversations = [
      { id: 4, title: "First", created_at: "2026-10-20T12:00:00", updated_at: "2026-10-20T12:00:00" },
      { id: 5, title: "Second", created_at: "2026-10-20T12:00:00", updated_at: "2026-10-20T12:00:00" },
    ]
    getCopilotConversations.mockResolvedValue(conversations)
    getCopilotConversation.mockImplementation((id) => Promise.resolve({
      messages: [{ id: Number(id) * 10, role: "assistant", content: `Transcript ${id}`, context_sources: [] }],
      has_more: false,
      next_cursor: null,
    }))
    let resolveChat
    sendCopilotMessage.mockReturnValue(new Promise((resolve) => { resolveChat = resolve }))

    render(<CareerCopilot />)
    expect(await screen.findByText("Transcript 4")).toBeTruthy()
    fireEvent.change(screen.getByLabelText("Message Career Copilot"), {
      target: { value: "Summarize the first resume" },
    })
    fireEvent.click(screen.getByRole("button", { name: "Send" }))
    expect(await screen.findByText("Career Copilot is thinking...")).toBeTruthy()

    fireEvent.click(screen.getByRole("button", { name: "Second" }))
    expect(await screen.findByText("Transcript 5")).toBeTruthy()

    await act(async () => resolveChat({
      conversation_id: 4,
      message: {
        id: 99,
        role: "assistant",
        content: "STALE REPLY FROM CONVERSATION 4",
        context_sources: [],
        created_at: "2026-10-20T12:00:02",
      },
    }))

    await waitFor(() => expect(screen.queryByText("Career Copilot is thinking...")).toBeNull())
    expect(screen.queryByText("STALE REPLY FROM CONVERSATION 4")).toBeNull()
    expect(screen.getByText("Transcript 5")).toBeTruthy()
  })

  it("drops an in-flight reply after the conversation is deleted", async () => {
    getCopilotConversations.mockResolvedValue([
      { id: 8, title: "Doomed", created_at: "2026-10-20T12:00:00", updated_at: "2026-10-20T12:00:00" },
    ])
    getCopilotConversation.mockResolvedValue({ messages: [], has_more: false, next_cursor: null })
    deleteCopilotConversation.mockResolvedValue(undefined)
    let resolveChat
    sendCopilotMessage.mockReturnValue(new Promise((resolve) => { resolveChat = resolve }))

    render(<CareerCopilot />)
    fireEvent.change(await screen.findByLabelText("Message Career Copilot"), {
      target: { value: "Anything" },
    })
    fireEvent.click(screen.getByRole("button", { name: "Send" }))
    expect(await screen.findByText("Career Copilot is thinking...")).toBeTruthy()

    fireEvent.click(screen.getByRole("button", { name: "Delete" }))
    await waitFor(() => expect(deleteCopilotConversation).toHaveBeenCalledWith("8"))

    await act(async () => resolveChat({
      conversation_id: 8,
      message: { id: 100, role: "assistant", content: "DELETED REPLY", context_sources: [], created_at: "x" },
    }))
    await waitFor(() => expect(screen.queryByText("Career Copilot is thinking...")).toBeNull())
    expect(screen.queryByText("DELETED REPLY")).toBeNull()
  })

  it("loads earlier messages through the history cursor", async () => {
    getCopilotConversations.mockResolvedValue([
      { id: 12, title: "Long chat", created_at: "2026-10-20T12:00:00", updated_at: "2026-10-20T12:00:00" },
    ])
    getCopilotConversation
      .mockResolvedValueOnce({
        messages: [{ id: 30, role: "assistant", content: "Newest reply", context_sources: [] }],
        has_more: true,
        next_cursor: 30,
      })
      .mockResolvedValueOnce({
        messages: [{ id: 20, role: "assistant", content: "Older reply", context_sources: [] }],
        has_more: false,
        next_cursor: null,
      })

    render(<CareerCopilot />)
    expect(await screen.findByText("Newest reply")).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Load earlier messages" }))

    expect(await screen.findByText("Older reply")).toBeTruthy()
    expect(getCopilotConversation).toHaveBeenLastCalledWith("12", { beforeId: 30 })
    expect(screen.queryByRole("button", { name: "Load earlier messages" })).toBeNull()
  })

  it("renders assistant Markdown but keeps user text literal", async () => {
    getCopilotConversations.mockResolvedValue([
      { id: 13, title: "Markdown", created_at: "2026-10-20T12:00:00", updated_at: "2026-10-20T12:00:00" },
    ])
    getCopilotConversation.mockResolvedValue({
      messages: [
        { id: 40, role: "user", content: "**not bold**", context_sources: [] },
        { id: 41, role: "assistant", content: "## Next steps\n- **Update** your resume", context_sources: [] },
      ],
      has_more: false,
      next_cursor: null,
    })

    render(<CareerCopilot />)
    expect(await screen.findByRole("heading", { name: "Next steps" })).toBeTruthy()
    expect(screen.getByText("Update").tagName).toBe("STRONG")
    expect(screen.getByText("**not bold**")).toBeTruthy()
  })
})

it('fills a conversation starter without sending or changing records', async () => {
  render(<CareerCopilot />)
  fireEvent.click(await screen.findByRole('button', {name:'Explain my job matches.'}))
  expect(screen.getByLabelText('Message Career Copilot').value).toBe('Explain my job matches.')
  expect(sendCopilotMessage).not.toHaveBeenCalled()
})
