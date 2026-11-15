import { useEffect, useRef, useState } from "react"
import {
  createProfileEntry, deleteProfileEntry, updateProfileEntry,
} from "../../services/profileService"
import {
  collectionDefinitions, collectionFormFromItem, collectionPatch,
  collectionPayload, issuesToFieldErrors, validateCollection,
} from "../../utils/profileForms"
import { CheckboxField, Field, FormErrors } from "./Fields"

function itemTitle(collection, item) {
  if (collection === "education") return item.institution
  if (collection === "experience") return `${item.title} at ${item.company}`
  if (collection === "leadership") return `${item.title} · ${item.organization}`
  if (collection === "languages") return item.language
  return item.name
}

function itemDetail(collection, item) {
  if (collection === "education") return [item.degree, item.field_of_study].filter(Boolean).join(" · ")
  if (collection === "experience") return [item.employment_type?.replaceAll("_", " "), item.location].filter(Boolean).join(" · ")
  if (collection === "projects") return [item.role, item.url].filter(Boolean).join(" · ")
  if (collection === "leadership") return [item.is_current ? "current" : null, item.start_date ? `${item.start_date} → ${item.end_date ?? "present"}` : null].filter(Boolean).join(" · ")
  if (collection === "languages") return item.proficiency?.replaceAll("_", " ")
  return [item.issuing_organization, item.credential_id].filter(Boolean).join(" · ")
}

function CollectionSection({ collection, items, options, busy, onMutate, number }) {
  const definition = collectionDefinitions[collection]
  const [showForm, setShowForm] = useState(false)
  const [editing, setEditing] = useState(null)
  const [form, setForm] = useState(() => collectionFormFromItem(collection))
  const [errors, setErrors] = useState({})
  const [localStatus, setLocalStatus] = useState("")
  const formRef = useRef(null)
  const limit = options.limits[definition.limitKey]

  useEffect(() => {
    if (showForm) formRef.current?.querySelector("input:not([type=checkbox]), select, textarea")?.focus()
  }, [showForm, editing])

  function openForm(item = null) {
    setEditing(item)
    setForm(collectionFormFromItem(collection, item))
    setErrors({})
    setLocalStatus("")
    setShowForm(true)
  }

  function closeForm() {
    setShowForm(false)
    setEditing(null)
    setErrors({})
    setLocalStatus("")
  }

  function change(field, value) {
    setForm((previous) => ({
      ...previous,
      [field]: value,
      ...((collection === "experience" || collection === "leadership") && field === "is_current" && value ? { end_date: "" } : {}),
    }))
    setErrors((previous) => {
      const next = { ...previous }
      delete next[field]
      return next
    })
    setLocalStatus("")
  }

  async function submit(event) {
    event.preventDefault()
    const body = collectionPayload(collection, form)
    const validation = validateCollection(collection, body, options)
    setErrors(validation)
    setLocalStatus("")
    if (Object.keys(validation).length) return

    const patch = editing ? collectionPatch(collection, body, editing) : body
    if (editing && Object.keys(patch).length === 0) {
      setLocalStatus("No changes to save.")
      return
    }

    try {
      await onMutate(
        () => editing
          ? updateProfileEntry(collection, editing.id, patch)
          : createProfileEntry(collection, body),
        editing ? `${definition.title} updated.` : `${definition.title} added.`,
      )
      closeForm()
    } catch (error) {
      if (error?.status === 422) setErrors(issuesToFieldErrors(error.issues))
    }
  }

  async function remove(item) {
    if (!window.confirm(`Delete ${definition.singular} "${itemTitle(collection, item)}"? This cannot be undone.`)) return
    try {
      await onMutate(() => deleteProfileEntry(collection, item.id), `${definition.title} deleted.`)
      if (editing?.id === item.id) closeForm()
    } catch {
      // The page shows the server or network error; leave the item visible.
    }
  }

  return (
    <section id={collection} aria-labelledby={`${collection}-heading`}
      className="scroll-mt-6 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-7">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs font-bold uppercase tracking-widest text-teal-700">{number} / Your story</p>
          <h2 id={`${collection}-heading`} className="mt-1 text-2xl font-bold tracking-tight text-slate-950">{definition.title}</h2>
          <p className="mt-2 max-w-xl text-sm leading-6 text-slate-600">{definition.description}</p>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-xs font-medium text-slate-500">{items.length} / {limit}</span>
          <button type="button" disabled={busy || items.length >= limit}
            onClick={() => showForm && !editing ? closeForm() : openForm()}
            className="min-h-11 rounded-xl border border-teal-700 px-4 py-2 text-sm font-semibold text-teal-800 transition hover:bg-teal-50 disabled:cursor-not-allowed disabled:opacity-50">
            {showForm && !editing ? "Cancel" : `+ Add ${definition.singular}`}
          </button>
        </div>
      </div>

      {items.length >= limit && <p className="mt-3 text-sm text-amber-800">You have reached this section's limit.</p>}

      {showForm && (
        <form ref={formRef} onSubmit={submit} noValidate
          aria-label={editing ? `Edit ${definition.singular}` : `Add ${definition.singular}`}
          className="mt-6 rounded-xl border border-teal-200 bg-teal-50/40 p-4 sm:p-5">
          <fieldset disabled={busy} className="space-y-5">
            <legend className="mb-4 text-base font-bold text-slate-900">
              {editing ? `Edit ${definition.singular}` : `New ${definition.singular}`}
            </legend>
            <div className="grid gap-4 sm:grid-cols-2">
              {definition.fields.map((field) => (
                <div key={field.name} className={field.type === "textarea" || field.type === "tags" ? "sm:col-span-2" : ""}>
                  {field.type === "checkbox" ? (
                    <CheckboxField id={`${collection}-${field.name}`} label={field.label}
                      checked={form[field.name]}
                      onChange={(event) => change(field.name, event.target.checked)} />
                  ) : (
                    <Field {...field} id={`${collection}-${field.name}`}
                      value={form[field.name]} error={errors[field.name]}
                      options={field.choices ? options[field.choices] : undefined}
                      disabled={collection === "experience" && field.name === "end_date" && form.is_current}
                      onChange={(event) => change(field.name, event.target.value)} />
                  )}
                </div>
              ))}
            </div>
            <FormErrors errors={errors} />
            {localStatus && <p role="status" className="text-sm text-slate-600">{localStatus}</p>}
            <div className="flex flex-wrap gap-3 pt-2">
              <button type="submit" className="rounded-xl bg-teal-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-50">
                {busy ? "Saving..." : editing ? "Save changes" : `Save ${definition.singular}`}
              </button>
              <button type="button" onClick={closeForm} className="rounded-xl px-4 py-2.5 text-sm font-medium text-slate-600 hover:bg-white">
                Cancel
              </button>
            </div>
          </fieldset>
        </form>
      )}

      {items.length === 0 ? (
        <p className="mt-6 rounded-xl border border-dashed border-slate-200 bg-slate-50 px-5 py-8 text-sm text-slate-600">
          No {definition.title.toLowerCase()} yet. Add an entry when you are ready.
        </p>
      ) : (
        <ul className="mt-6 space-y-3">
          {items.map((item) => (
            <li key={item.id} className="flex flex-col justify-between gap-3 rounded-xl border border-slate-200 p-4 sm:flex-row sm:items-center">
              <div className="min-w-0">
                <h3 className="font-semibold text-slate-900">{itemTitle(collection, item)}</h3>
                {itemDetail(collection, item) && <p className="mt-1 break-words text-sm text-slate-600">{itemDetail(collection, item)}</p>}
              </div>
              <div className="flex shrink-0 gap-2">
                <button type="button" disabled={busy} onClick={() => openForm(item)}
                  aria-label={`Edit ${definition.singular}: ${itemTitle(collection, item)}`}
                  className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50">Edit</button>
                <button type="button" disabled={busy} onClick={() => remove(item)}
                  aria-label={`Delete ${definition.singular}: ${itemTitle(collection, item)}`}
                  className="rounded-lg border border-red-200 px-3 py-2 text-sm font-medium text-red-700 hover:bg-red-50 disabled:opacity-50">Delete</button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

export default CollectionSection
