import { useState } from 'react'

export default function ExtractedResumeReview({ extraction, onConfirm }) {
  const [rows, setRows] = useState(() => extraction.sections.flatMap(section => section.items.map(item => ({
    ...item,
    section: section.heading,
    confirmed: false,
  }))))
  const [contacts, setContacts] = useState(() => [...new Set([
    ...(extraction.emails || []),
    ...(extraction.phones || []),
    ...(extraction.links || []),
  ].filter(Boolean))].slice(0, 3))
  const [contactConfirmed, setContactConfirmed] = useState(false)
  const [message, setMessage] = useState('')

  function update(index, field, value) {
    setRows(values => values.map((row, i) => i === index
      ? { ...row, [field]: value, ...(field === 'text' || field === 'section' ? { confirmed: false } : {}) }
      : row))
    setMessage('')
  }

  function confirm() {
    const facts = rows
      .filter(row => row.confirmed && row.text.trim() && row.section.trim())
      .map(({ section, text }) => ({ section, text, confirmed: true }))
    const confirmedContacts = contactConfirmed
      ? contacts.map(line => line.trim()).filter(Boolean)
      : null
    onConfirm(facts, confirmedContacts)
    const contactCount = confirmedContacts?.length || 0
    setMessage(`${facts.length} user-confirmed facts and ${contactCount} confirmed contact details selected for the next draft.`)
  }

  return (
    <details className="mt-5 rounded-xl border border-ink-200 p-4">
      <summary className="cursor-pointer font-semibold">Review and correct extracted fields</summary>
      <p className="my-3 text-sm text-ink-600">{extraction.disclosure} Corrections you confirm are saved as user-confirmed facts, not verified source excerpts. The uploaded file stays unchanged. Generate a new draft to include these facts.</p>
      <fieldset className="mb-4 rounded-lg border border-ink-200 p-3">
        <legend className="px-1 text-sm font-semibold">Contact details</legend>
        <p className="mb-2 text-xs text-ink-600">Review the exact details below. They are parser suggestions until you confirm them.</p>
        <div className="space-y-2">
          {contacts.map((contact, index) => (
            <div key={index} className="flex items-end gap-2">
              <label className="min-w-0 flex-1 text-xs">Contact detail {index + 1}
                <input
                  aria-label={`Extracted contact detail ${index + 1}`}
                  className="studio-control"
                  maxLength="200"
                  value={contact}
                  onChange={event => {
                    setContacts(values => values.map((line, row) => row === index ? event.target.value : line))
                    setContactConfirmed(false)
                    setMessage('')
                  }}
                />
              </label>
              <button
                type="button"
                className="min-h-11 px-2 text-xs underline"
                aria-label={`Remove extracted contact detail ${index + 1}`}
                onClick={() => {
                  setContacts(values => values.filter((_, row) => row !== index))
                  setContactConfirmed(false)
                  setMessage('')
                }}
              >Remove</button>
            </div>
          ))}
          {contacts.length === 0 && <p className="text-xs text-ink-600">No unambiguous contact fields detected.</p>}
        </div>
        {contacts.length < 3 && <button
          type="button"
          className="mt-2 min-h-11 text-xs font-semibold text-brand-700 underline"
          onClick={() => {
            setContacts(values => [...values, ''])
            setContactConfirmed(false)
          }}
        >Add contact detail</button>}
        <label className="mt-2 flex min-h-11 items-center gap-2 text-sm">
          <input type="checkbox" checked={contactConfirmed} onChange={event => setContactConfirmed(event.target.checked)} />
          I confirm these contact details are accurate and want them in my next draft.
        </label>
      </fieldset>
      <div className="max-h-96 space-y-3 overflow-auto">
        {rows.map((row, index) => <div key={index} className="rounded-lg border border-ink-200 p-3">
          <label className="text-xs">Section<input aria-label={`Extracted section ${index + 1}`} className="studio-control" value={row.section} onChange={event => update(index, 'section', event.target.value)} /></label>
          <label className="text-xs">Extracted fact<textarea aria-label={`Extracted fact ${index + 1}`} className="studio-control" value={row.text} onChange={event => update(index, 'text', event.target.value)} /></label>
          <p className="my-2 text-xs text-ink-600">Source line {row.source_line || 'new user entry'} · {row.dates?.length ? `Date mentions: ${row.dates.join(', ')}` : 'No date inferred'}</p>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={row.confirmed} onChange={event => update(index, 'confirmed', event.target.checked)} />I confirm this fact and section are accurate.</label>
        </div>)}
      </div>
      <div className="mt-3 flex flex-wrap gap-3">
        <button type="button" className="min-h-11 rounded-lg border border-ink-300 px-4 text-sm" onClick={() => setRows(values => [...values, { section: 'Custom section', text: '', confirmed: false }])}>Add a fact or custom section</button>
        <button type="button" className="min-h-11 rounded-lg bg-brand-700 px-4 text-sm text-white" onClick={confirm}>Use confirmed facts</button>
      </div>
      {message && <p role="status" className="mt-2 text-sm">{message}</p>}
    </details>
  )
}
