import { useEffect, useRef, useState } from "react"
import { deleteCopilotConversation, getCopilotConversation, getCopilotConversations, sendCopilotMessage } from "../services/api"

const starters = [
  { title: "Understand my resume", prompt: "Summarize my resume and the skills detected in it." },
  { title: "Explain my job matches", prompt: "Help me understand how my job matches are calculated." },
  { title: "Find my skill gaps", prompt: "How can I identify skills I should improve for my target roles?" },
]

function CareerCopilot() {
  const [messages, setMessages] = useState([])
  const [conversations, setConversations] = useState([])
  const [conversationId, setConversationId] = useState(null)
  const [historyLoading, setHistoryLoading] = useState(true)
  const [draft, setDraft] = useState("")
  const [sending, setSending] = useState(false)
  const [error, setError] = useState("")
  const listRef = useRef(null)
  const inputRef = useRef(null)

  useEffect(() => {
    let active = true
    getCopilotConversations()
      .then(items => { if (active) setConversations(items || []) })
      .catch(err => { if (active) setError(err.message || "Could not load chat history.") })
      .finally(() => { if (active) setHistoryLoading(false) })
    return () => { active = false }
  }, [])

  useEffect(() => {
    if (listRef.current) listRef.current.scrollTop = listRef.current.scrollHeight
  }, [messages, sending])

  async function submitMessage(value = draft) {
    const content = value.trim()
    if (!content || sending) return
    setError("")
    setDraft("")
    const pendingMessageId = crypto.randomUUID()
    setMessages(current => [...current, { id: pendingMessageId, role: "user", content }])
    setSending(true)
    try {
      const result = await sendCopilotMessage(content, conversationId)
      setConversationId(result.conversation_id)
      getCopilotConversations().then(history => setConversations(history || [])).catch(() => {})

      setMessages(current => [...current, {
        id: crypto.randomUUID(),
        role: "assistant",
        content: result?.message || "I couldn't generate a response. Please try again.",
        toolCalls: result?.tool_calls_used ?? 0,
      }])
    } catch (err) {
      setMessages(current => current.filter(message => message.id !== pendingMessageId))
      setError(err.message || "Career Copilot couldn't respond. Please try again.")
      setDraft(content)
    } finally {
      setSending(false)
      inputRef.current?.focus()
    }
  }

  function handleSubmit(event) {
    event.preventDefault()
    submitMessage()
  }

  function handleKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault()
      submitMessage()
    }
  }

  async function openConversation(id) {
    if (sending) return
    setError("")
    try {
      const data = await getCopilotConversation(id)
      setConversationId(data.id)
      setMessages((data.messages || []).map(item => ({
        id: item.id, role: item.role, content: item.content, toolCalls: item.tool_calls_used || 0,
      })))
    } catch (err) {
      setError(err.message || "Could not open this conversation.")
    }
  }

  async function removeConversation(id) {
    if (sending) return
    try {
      await deleteCopilotConversation(id)
      setConversations(items => items.filter(item => item.id !== id))
      if (conversationId === id) clearConversation()
    } catch (err) {
      setError(err.message || "Could not delete this conversation.")
    }
  }

  function clearConversation() {
    setConversationId(null)
    setMessages([])
    setError("")
    setDraft("")
    inputRef.current?.focus()
  }

  return (
    <main className="min-h-[calc(100vh-72px)] bg-canvas px-4 py-8 sm:px-6 lg:py-10">
      <div className="mx-auto flex w-full max-w-7xl flex-col">
        <header className="mb-7 flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-brand-700">Career intelligence</p>
            <h1 className="mt-2 text-3xl font-semibold tracking-tight text-ink-950 sm:text-4xl">Career Copilot</h1>
            <p className="mt-2 max-w-2xl text-sm leading-6 text-ink-600 sm:text-base">A practical assistant for understanding your resume, job matches, and skill gaps.</p>
          </div>
          {messages.length > 0 && (
            <button type="button" onClick={clearConversation} className="rounded-full border border-ink-200 bg-white px-4 py-2 text-sm font-medium text-ink-700 transition hover:bg-ink-50">New conversation</button>
          )}
        </header>

        <div className="grid gap-5 lg:grid-cols-[250px_minmax(0,1fr)]">
        <aside className="rounded-3xl border border-ink-200 bg-white p-4 shadow-sm">
          <div className="mb-3 flex items-center justify-between gap-2"><h2 className="text-sm font-semibold text-ink-900">Your conversations</h2><button type="button" onClick={clearConversation} className="rounded-lg bg-brand-50 px-2.5 py-1.5 text-xs font-semibold text-brand-800 hover:bg-brand-100">New</button></div>
          {historyLoading ? <p className="px-2 py-4 text-xs text-ink-500">Loading history…</p> : conversations.length === 0 ? <p className="px-2 py-4 text-xs leading-5 text-ink-500">Your saved chats will appear here.</p> : <ul className="max-h-[55vh] space-y-1 overflow-y-auto">{conversations.map(item => <li key={item.id} className={`group flex items-center gap-1 rounded-xl ${conversationId === item.id ? "bg-brand-50" : "hover:bg-ink-50"}`}><button type="button" onClick={() => openConversation(item.id)} className="min-w-0 flex-1 px-3 py-2.5 text-left text-xs font-medium text-ink-800"><span className="block truncate">{item.title}</span><span className="mt-1 block text-[10px] text-ink-500">{new Date(item.updated_at).toLocaleDateString()}</span></button><button type="button" onClick={() => removeConversation(item.id)} aria-label={`Delete conversation: ${item.title}`} className="mr-1 rounded-lg px-2 py-2 text-xs text-ink-400 opacity-100 hover:bg-red-50 hover:text-red-700 sm:opacity-0 sm:group-hover:opacity-100">×</button></li>)}</ul>}
        </aside>
        <section className="flex min-h-[62vh] flex-col overflow-hidden rounded-3xl border border-ink-200 bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-ink-100 px-5 py-4 sm:px-7">
            <div className="flex items-center gap-3">
              <span aria-hidden="true" className="flex h-10 w-10 items-center justify-center rounded-2xl bg-brand-700 text-sm font-bold text-white">C</span>
              <div>
                <p className="text-sm font-semibold text-ink-950">CareerMatch AI</p>
                <p className="text-xs text-ink-500">Career Copilot · Read-only assistance</p>
              </div>
            </div>
            <span className="rounded-full bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-800">Candidate space</span>
          </div>

          <div ref={listRef} aria-live="polite" aria-label="Conversation" className="flex-1 space-y-5 overflow-y-auto bg-ink-50/60 px-4 py-6 sm:px-7">
            {messages.length === 0 ? (
              <div className="mx-auto flex min-h-[390px] max-w-2xl flex-col justify-center">
                <div className="mb-6 text-center">
                  <div aria-hidden="true" className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl border border-brand-100 bg-brand-50 text-2xl text-brand-700">✳</div>
                  <h2 className="mt-5 text-xl font-semibold tracking-tight text-ink-950">What are we working on today?</h2>
                  <p className="mt-2 text-sm leading-6 text-ink-600">Ask a question about your career data. Copilot can use your own saved resume and match information when available.</p>
                </div>
                <div className="grid gap-3 sm:grid-cols-3">
                  {starters.map(item => (
                    <button key={item.title} type="button" disabled={sending} onClick={() => submitMessage(item.prompt)} className="rounded-2xl border border-ink-200 bg-white p-4 text-left transition hover:border-brand-300 hover:bg-brand-50/60 disabled:opacity-50">
                      <span className="block text-sm font-semibold text-ink-900">{item.title}</span>
                      <span className="mt-2 block text-xs leading-5 text-ink-500">{item.prompt}</span>
                    </button>
                  ))}
                </div>
              </div>
            ) : messages.map(message => (
              <div key={message.id} className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}>
                <article className={`max-w-[88%] rounded-2xl px-4 py-3 shadow-sm sm:max-w-[78%] ${message.role === "user" ? "rounded-br-md bg-brand-700 text-white" : "rounded-bl-md border border-ink-200 bg-white text-ink-900"}`}>
                  <p className="whitespace-pre-wrap text-sm leading-7">{message.content}</p>
                  {message.role === "assistant" && message.toolCalls > 0 && <p className="mt-3 border-t border-ink-100 pt-2 text-[11px] text-ink-500">Used {message.toolCalls} read-only data {message.toolCalls === 1 ? "tool" : "tools"}</p>}
                </article>
              </div>
            ))}
            {sending && (
              <div role="status" className="flex justify-start">
                <div className="rounded-2xl rounded-bl-md border border-ink-200 bg-white px-4 py-3 text-sm text-ink-600 shadow-sm"><span className="mr-2 inline-block h-2 w-2 animate-pulse rounded-full bg-brand-600" />Thinking through your question…</div>
              </div>
            )}
          </div>

          <div className="border-t border-ink-100 bg-white p-4 sm:p-6">
            {error && <div role="alert" className="mb-3 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"><span>{error}</span><button type="button" onClick={() => submitMessage(draft)} disabled={sending || !draft.trim()} className="font-semibold underline disabled:opacity-50">Retry</button></div>}
            <form onSubmit={handleSubmit} className="rounded-2xl border border-ink-300 bg-white p-2 shadow-sm focus-within:border-brand-500 focus-within:ring-2 focus-within:ring-brand-100">
              <label htmlFor="copilot-message" className="sr-only">Message Career Copilot</label>
              <textarea id="copilot-message" ref={inputRef} rows={2} maxLength={8000} value={draft} onChange={event => setDraft(event.target.value)} onKeyDown={handleKeyDown} placeholder="Ask about your resume, matches, or skill gaps…" className="max-h-40 min-h-14 w-full resize-y bg-transparent px-3 py-2 text-sm leading-6 text-ink-900 outline-none placeholder:text-ink-400" />
              <div className="flex items-center justify-between gap-3 px-2 pb-1">
                <p className="text-[11px] text-ink-500">Enter to send · Shift + Enter for a new line</p>
                <button type="submit" disabled={!draft.trim() || sending} className="inline-flex min-h-10 items-center gap-2 rounded-xl bg-brand-700 px-5 py-2 text-sm font-semibold text-white transition hover:bg-brand-800 disabled:cursor-not-allowed disabled:opacity-45">{sending ? "Sending…" : "Send"} <span aria-hidden="true">↗</span></button>
              </div>
            </form>
            <p className="mt-3 text-center text-[11px] leading-5 text-ink-500">Copilot provides guidance, not hiring guarantees. Your conversations are saved to your account. Only you can access or delete your chat history.</p>
          </div>
        </section>
      </div>
      </div>
    </main>
  )
}

export default CareerCopilot
