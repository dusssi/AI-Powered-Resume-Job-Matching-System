import { useState } from "react"
import { Field, FormErrors } from "./Fields"
import {
  basicsFields, basicsFormFromProfile, basicsPayload, issuesToFieldErrors,
  validateBasics,
} from "../../utils/profileForms"

function BasicsForm({ profile, options, busy, onSave }) {
  const [form, setForm] = useState(() => basicsFormFromProfile(profile))
  const [errors, setErrors] = useState({})

  function change(name, value) {
    setForm((previous) => ({ ...previous, [name]: value }))
    setErrors((previous) => ({ ...previous, [name]: undefined }))
  }

  async function submit(event) {
    event.preventDefault()
    const body = basicsPayload(form)
    const validation = validateBasics(body)
    setErrors(validation)
    if (Object.keys(validation).length) return

    try {
      const updated = await onSave(body)
      setForm(basicsFormFromProfile(updated))
    } catch (error) {
      if (error?.status === 422) setErrors(issuesToFieldErrors(error.issues))
    }
  }

  return (
    <section id="basics" aria-labelledby="basics-heading" className="scroll-mt-6 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-7">
      <div className="mb-6">
        <p className="text-xs font-bold uppercase tracking-widest text-teal-700">01 / About you</p>
        <h2 id="basics-heading" className="mt-1 text-2xl font-bold tracking-tight text-slate-950">The essentials</h2>
        <p className="mt-2 text-sm leading-6 text-slate-600">Tell employers who you are. Nothing is published until you save.</p>
      </div>
      <form onSubmit={submit} noValidate>
        <fieldset disabled={busy} className="space-y-5">
          <div className="grid gap-5 sm:grid-cols-2">
            {basicsFields.map((field) => (
              <div key={field.name} className={field.type === "textarea" ? "sm:col-span-2" : ""}>
                <Field {...field} id={`basics-${field.name}`} value={form[field.name]}
                  onChange={(event) => change(field.name, event.target.value)}
                  options={field.choices ? options[field.choices] : undefined}
                  error={errors[field.name]} />
              </div>
            ))}
          </div>
          <FormErrors errors={errors} />
          <div className="flex flex-wrap items-center gap-3 border-t border-slate-100 pt-5">
            <button type="submit" className="min-h-11 rounded-xl bg-teal-700 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-teal-800 focus-visible:ring-2 focus-visible:ring-teal-500 disabled:opacity-50">
              {busy ? "Saving..." : "Save basics"}
            </button>
            <span className="text-xs text-slate-500">Saving replaces the basics shown here, not other sections.</span>
          </div>
        </fieldset>
      </form>
    </section>
  )
}

export default BasicsForm
