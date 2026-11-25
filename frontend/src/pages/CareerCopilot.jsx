import { useCallback, useEffect, useRef, useState } from "react"
import {
  createCopilotConversation,
  deleteCopilotConversation,
  getCopilotConversation,
  getCopilotConversations,
  sendCopilotMessage,
} from "../services/api"
import Markdown from "../components/Markdown"

function CareerCopilot() {
  const [conversations, setConversations] = useState([])
  const [conversationId, setConversationId] = useState("")
  const [messages, setMessages] = useState([])
  const [draft, setDraft] = useState("")
  const [loadingList, setLoadingList] = useState(true)
  const [loadingConversation, setLoadingConversation] = useState(false)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState("")
  const [listError, setListError] = useState("")
  const skipConversationLoad = useRef("")
  const requestSequence = useRef(0)
  const [historyCursor, setHistoryCursor] = useState(null)
  const [hasEarlierMessages, setHasEarlierMessages] = useState(false)
  const [loadingEarlier, setLoadingEarlier] = useState(false)

  useEffect(() => {
    let active = true
    getCopilotConversations()
      .then((items) => {
        if (!active) return
        setConversations(items)
        if (items.length) setConversationId(String(items[0].id))
      })
      .catch((err) => {
        if (active) setListError(err.message || "Could not load your conversations.")
      })
      .finally(() => {
        if (active) setLoadingList(false)
      })
    return () => { active = false }
  }, [])

  // Every conversation load or send takes a sequence number. Responses whose
  // sequence is stale - because the user switched, created or deleted a
  // conversation meanwhile - are dropped instead of overwriting the transcript.
  useEffect(() => {
    if (!conversationId) {
      // Deletion already clears the transcript; nothing to load here.
      return undefined
    }
    if (skipConversationLoad.current === conversationId) {
      skipConversationLoad.current = ""
      return undefined
    }
    const sequence = requestSequence.current + 1
    requestSequence.current = sequence
    setLoadingConversation(true)
    setError("")
    getCopilotConversation(conversationId)
      .then((conversation) => {
        if (requestSequence.current !== sequence) return
        setMessages(conversation.messages || [])
        setHistoryCursor(conversation.next_cursor ?? null)
        setHasEarlierMessages(Boolean(conversation.has_more))
      })
      .catch((err) => {
        if (requestSequence.current !== sequence) return
        setError(err.message || "Could not load this conversation.")
      })
      .finally(() => {
        if (requestSequence.current !== sequence) return
        setLoadingConversation(false)
      })
    return undefined
  }, [conversationId])

  const loadEarlierMessages = useCallback(async () => {
    if (!conversationId || !historyCursor || loadingEarlier) return
    const sequence = requestSequence.current
    setLoadingEarlier(true)
    try {
      const page = await getCopilotConversation(conversationId, { beforeId: historyCursor })
      if (requestSequence.current !== sequence) return
      setMessages((items) => [...(page.messages || []), ...items])
      setHistoryCursor(page.next_cursor ?? null)
      setHasEarlierMessages(Boolean(page.has_more))
    } catch (err) {
      if (requestSequence.current === sequence) {
        setError(err.message || "Could not load earlier messages.")
      }
    } finally {
      if (requestSequence.current === sequence) setLoadingEarlier(false)
    }
  }, [conversationId, historyCursor, loadingEarlier])

  /** Switching context invalidates in-flight turns and clears their spinner. */
  function selectConversation(nextId) {
    requestSequence.current += 1
    setSending(false)
    setLoadingConversation(false)
    setConversationId(nextId)
  }

  async function handleNewConversation() {
    setError("")
    try {
      const sequence = requestSequence.current + 1
      requestSequence.current = sequence
      setSending(false)
      const conversation = await createCopilotConversation()
      if (requestSequence.current !== sequence) return
      setConversations((items) => [conversation, ...items])
      setConversationId(String(conversation.id))
    } catch (err) {
      setError(err.message || "Could not create a conversation.")
    }
  }

  async function handleDeleteConversation() {
    if (!conversationId) return
    const deletingId = conversationId
    requestSequence.current += 1
    setSending(false)
    setError("")
    try {
      await deleteCopilotConversation(deletingId)
      const remaining = conversations.filter((item) => String(item.id) !== deletingId)
      setConversations(remaining)
      setConversationId(remaining.length ? String(remaining[0].id) : "")
      setMessages([])
    } catch (err) {
      setError(err.message || "Could not delete this conversation.")
    }
  }

  async function handleSubmit(event) {
    event.preventDefault()
    const message = draft.trim()
    if (!message || sending) return
    const sequence = requestSequence.current + 1
    requestSequence.current = sequence
    setSending(true)
    setError("")
    try {
      let activeId = conversationId
      if (!activeId) {
        const conversation = await createCopilotConversation(message.slice(0, 120))
        if (requestSequence.current !== sequence) return
        activeId = String(conversation.id)
        setConversations((items) => [conversation, ...items])
        skipConversationLoad.current = activeId
        setConversationId(activeId)
      }
      const response = await sendCopilotMessage(Number(activeId), message)
      if (requestSequence.current !== sequence) return
      const userMessage = {
        id: `local-${Date.now()}`,
        role: "user",
        content: message,
        context_sources: [],
        tool_calls_used: 0,
      }
      setMessages((items) => [...items, userMessage, response.message])
      setConversations((items) => {
        const selected = items.find((item) => String(item.id) === activeId)
        if (!selected) return items
        const updated = { ...selected, updated_at: response.message.created_at }
        return [updated, ...items.filter((item) => String(item.id) !== activeId)]
      })
      setDraft("")
    } catch (err) {
      if (requestSequence.current === sequence) {
        setError(err.message || "Career Copilot could not respond.")
      }
    } finally {
      if (requestSequence.current === sequence) setSending(false)
    }
  }

  const selectedConversation = conversations.find(
    (item) => String(item.id) === conversationId,
  )
  const providerMissing = /provider is not configured|not configured/i.test(error)

  return (
    <main className="min-h-[calc(100vh-64px)] bg-canvas px-4 py-8 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-7xl">
        <header className="mb-7 rounded-2xl border border-brand-200 bg-gradient-to-br from-brand-50 to-white p-6 sm:p-8">
          <p className="text-sm font-semibold uppercase tracking-wide text-brand-700">CareerMatch AI · Candidate workspace</p>
          <h1 className="mt-2 text-3xl font-bold tracking-tight text-ink-950">Career Copilot</h1>
          <p className="mt-2 max-w-3xl text-ink-600">Ask about your resume, stored job matches, or skill gaps. Personal facts are grounded in your own saved data.</p>
        </header>

        <div className="grid min-h-[65vh] gap-5 lg:grid-cols-[280px_minmax(0,1fr)]">
          <aside className="rounded-2xl border border-ink-200 bg-white p-4 shadow-sm">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-semibold text-ink-950">Conversations</h2>
              <button type="button" onClick={handleNewConversation} className="min-h-11 rounded-full bg-brand-700 px-3 py-2 text-xs font-semibold text-white hover:bg-brand-800">New</button>
            </div>
            {loadingList && <p role="status" className="mt-4 text-sm text-ink-600">Loading conversations...</p>}
            {listError && <p role="alert" className="mt-4 text-sm text-red-700">{listError}</p>}
            {!loadingList && !listError && conversations.length === 0 && <p className="mt-4 text-sm text-ink-600">No conversations yet. Start a new one below.</p>}
            <ul className="mt-4 space-y-2">
              {conversations.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    onClick={() => selectConversation(String(item.id))}
                    aria-current={String(item.id) === conversationId ? "true" : undefined}
                    className={`w-full rounded-xl px-3 py-3 text-left text-sm ${String(item.id) === conversationId ? "bg-brand-50 font-semibold text-brand-900" : "text-ink-700 hover:bg-ink-50"}`}
                  >
                    <span className="block truncate">{item.title}</span>
                  </button>
                </li>
              ))}
            </ul>
          </aside>

          <section className="flex min-h-[65vh] flex-col overflow-hidden rounded-2xl border border-ink-200 bg-white shadow-sm">
            <div className="flex items-center justify-between border-b border-ink-200 px-5 py-4">
              <div>
                <h2 className="font-semibold text-ink-950">{selectedConversation?.title || "New conversation"}</h2>
                <p className="mt-1 text-xs text-ink-600">Advice grounded in your saved resume and job matches. Your records change only through their editing controls.</p>
              </div>
              {conversationId && <button type="button" onClick={handleDeleteConversation} className="min-h-11 rounded-lg px-3 py-2 text-sm font-medium text-red-700 hover:bg-red-50">Delete</button>}
            </div>

            <div className="flex-1 space-y-4 overflow-y-auto p-5" aria-live="polite">
              {loadingConversation && <p role="status" className="text-sm text-ink-600">Loading conversation...</p>}
              {!loadingConversation && hasEarlierMessages && (
                <button
                  type="button"
                  onClick={loadEarlierMessages}
                  disabled={loadingEarlier}
                  className="mx-auto block rounded-full border border-ink-300 px-4 py-2 text-xs font-semibold text-ink-700 hover:bg-ink-50 disabled:opacity-50"
                >
                  {loadingEarlier ? "Loading earlier messages..." : "Load earlier messages"}
                </button>
              )}
              {!loadingConversation && messages.length === 0 && <div className="mx-auto mt-10 max-w-xl rounded-2xl border border-dashed border-ink-300 bg-canvas p-6 text-center"><h3 className="font-semibold text-ink-950">What would you like help with?</h3><p className="mt-2 text-sm text-ink-600">Try asking for a summary of one of your resumes, an explanation of a stored match, or a comparison of skills for a matched job.</p></div>}
              {messages.map((item) => (
                <article key={item.id} className={`max-w-3xl rounded-2xl p-4 ${item.role === "user" ? "ml-auto bg-brand-700 text-white" : "bg-canvas text-ink-900"}`}>
                  {item.role === "assistant"
                    ? <div className="break-words text-sm leading-6"><Markdown text={item.content} /></div>
                    : <p className="whitespace-pre-wrap break-words text-sm leading-6">{item.content}</p>}
                  {item.role === "assistant" && item.context_sources?.length > 0 && (
                    <details className="mt-3 border-t border-ink-200 pt-2 text-xs">
                      <summary className="cursor-pointer font-semibold">Sources used ({item.context_sources.length})</summary>
                      <ul className="mt-2 space-y-1 text-ink-600">
                        {item.context_sources.map((source, index) => <li key={`${source.tool}-${index}`}>{source.tool?.replaceAll("_", " ")}{source.filename ? ` · ${source.filename}` : ""}{source.job?.title ? ` · ${source.job.title}` : ""}</li>)}
                      </ul>
                    </details>
                  )}
                </article>
              ))}
              {sending && <p role="status" className="text-sm text-ink-600">Career Copilot is thinking...</p>}
            </div>

            {error && <div role="alert" className={`mx-5 mb-3 rounded-xl border p-4 text-sm ${providerMissing ? "border-amber-300 bg-amber-50 text-amber-950" : "border-red-200 bg-red-50 text-red-800"}`}>
              <strong>{providerMissing ? "Copilot is not configured" : "Request failed"}</strong>
              <p className="mt-1">{providerMissing ? "The server needs an OpenRouter API key and model configured before it can answer." : error}</p>
            </div>}

            <form onSubmit={handleSubmit} className="border-t border-ink-200 p-4">
              <div role="group" aria-label="Conversation starters" className="mb-3 flex flex-wrap gap-2">
                {['Summarize my saved resume.', 'Explain my job matches.', 'Help me plan my skill gaps.'].map(prompt=><button key={prompt} type="button" disabled={sending} onClick={()=>{setDraft(prompt);document.getElementById('copilot-message')?.focus()}} className="min-h-11 rounded-full border border-brand-200 bg-brand-50 px-3 text-xs font-medium text-brand-900 hover:bg-brand-100 disabled:opacity-50">{prompt}</button>)}
              </div>
              <label htmlFor="copilot-message" className="sr-only">Message Career Copilot</label>
              <div className="flex items-end gap-3">
                <textarea id="copilot-message" value={draft} onChange={(event) => setDraft(event.target.value)} maxLength={8000} rows={3} placeholder="Ask a career question..." className="min-h-12 flex-1 resize-y rounded-xl border border-ink-300 px-4 py-3 text-sm focus:border-brand-600 focus:outline-none" />
                <button type="submit" disabled={sending || !draft.trim()} className="min-h-12 rounded-xl bg-brand-700 px-5 py-3 text-sm font-semibold text-white hover:bg-brand-800 disabled:cursor-not-allowed disabled:opacity-50">{sending ? "Sending..." : "Send"}</button>
              </div>
              <p className="mt-2 text-xs text-ink-500">AI responses can be inaccurate. Verify any advice against your original resume and job posting.</p>
            </form>
          </section>
        </div>
      </div>
    </main>
  )
}

export default CareerCopilot
