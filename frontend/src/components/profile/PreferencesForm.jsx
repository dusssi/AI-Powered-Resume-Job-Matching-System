import { useState } from "react"
import { CheckboxField, ChoiceGroup, Field, FormErrors } from "./Fields"
import {
  issuesToFieldErrors, preferencesFormFromProfile, preferencesPayload,
  validatePreferences,
} from "../../utils/profileForms"

function PreferencesForm({ profile, options, busy, onSave }) {
  const [form, setForm] = useState(() => preferencesFormFromProfile(profile))
  const [errors, setErrors] = useState({})
  const maxLocations = options.limits.max_preferred_locations

  function change(name, value) {
    setForm((previous) => ({ ...previous, [name]: value }))
    setErrors((previous) => ({ ...previous, [name]: undefined }))
  }

  function toggle(name, option) {
    setForm((previous) => ({
      ...previous,
      [name]: previous[name].includes(option)
        ? previous[name].filter((value) => value !== option)
        : [...previous[name], option],
    }))
  }

  function updateLocation(index, name, value) {
    setForm((previous) => ({
      ...previous,
      preferred_locations: previous.preferred_locations.map((location, current) =>
        current === index ? { ...location, [name]: value } : location),
    }))
    setErrors((previous) => ({ ...previous, preferred_locations: undefined }))
  }

  async function submit(event) {
    event.preventDefault()
    const body = preferencesPayload(form)
    const validation = validatePreferences(body, options)
    setErrors(validation)
    if (Object.keys(validation).length) return

    try {
      const updated = await onSave(body)
      setForm(preferencesFormFromProfile(updated))
    } catch (error) {
      if (error?.status === 422) setErrors(issuesToFieldErrors(error.issues))
    }
  }

  return (
    <section id="preferences" aria-labelledby="preferences-heading" className="scroll-mt-6 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-7">
      <div className="mb-6">
        <p className="text-xs font-bold uppercase tracking-widest text-teal-700">02 / What comes next</p>
        <h2 id="preferences-heading" className="mt-1 text-2xl font-bold tracking-tight text-slate-950">Job preferences</h2>
        <p className="mt-2 text-sm leading-6 text-slate-600">Choose the kind of work you want. These choices do not change your saved resumes or matches.</p>
      </div>
      <form onSubmit={submit} noValidate>
        <fieldset disabled={busy} className="space-y-6">
          <ChoiceGroup id="preferred-domains" legend="Interested industries"
            options={options.domains} selected={form.preferred_domains}
            onToggle={(value) => toggle("preferred_domains", value)} />
          <ChoiceGroup id="preferred-work-modes" legend="Preferred work modes"
            options={options.work_modes} selected={form.preferred_work_modes}
            onToggle={(value) => toggle("preferred_work_modes", value)} />
          <Field id="preferred-roles" label="Roles you are looking for" type="textarea" rows={3}
            hint={`One role per line · up to ${options.limits.max_preferred_roles} roles`}
            value={form.preferred_roles} onChange={(event) => change("preferred_roles", event.target.value)}
            error={errors.preferred_roles} />
          <div>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h3 className="text-sm font-semibold text-slate-800">Preferred locations</h3>
              <button type="button" disabled={form.preferred_locations.length >= maxLocations}
                onClick={() => change("preferred_locations", [
                  ...form.preferred_locations, { city: "", state: "", country: "" },
                ])}
                className="min-h-11 text-sm font-semibold text-teal-700 hover:underline disabled:text-slate-400 disabled:no-underline">
                + Add location
              </button>
            </div>
            {form.preferred_locations.length === 0 && (
              <p className="mt-2 text-sm text-slate-500">No locations added. You can leave this open.</p>
            )}
            <div className="mt-3 space-y-3">
              {form.preferred_locations.map((location, index) => (
                <div key={index} className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                  <div className="mb-3 flex items-center justify-between">
                    <p className="text-sm font-medium text-slate-700">Location {index + 1}</p>
                    <button type="button" onClick={() => change("preferred_locations",
                      form.preferred_locations.filter((_, current) => current !== index))}
                      className="text-sm font-medium text-red-700 hover:underline"
                      aria-label={`Remove location ${index + 1}`}>Remove</button>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-3">
                    {(["city", "state", "country"]).map((part) => (
                      <Field key={part} id={`location-${index}-${part}`}
                        label={part === "state" ? "State or region" : part === "city" ? "City" : "Country"}
                        value={location[part]} maxLength={100}
                        onChange={(event) => updateLocation(index, part, event.target.value)} />
                    ))}
                  </div>
                </div>
              ))}
            </div>
            {errors.preferred_locations && <p role="alert" className="mt-2 text-sm text-red-700">{errors.preferred_locations}</p>}
          </div>
          <CheckboxField id="open-to-relocation" label="Open to relocation"
            checked={form.open_to_relocation}
            onChange={(event) => change("open_to_relocation", event.target.checked)} />
          <Field id="career-goals" label="Career goals" type="textarea" rows={3}
            maxLength={1500} value={form.career_goals} error={errors.career_goals}
            onChange={(event) => change("career_goals", event.target.value)} />
          <FormErrors errors={errors} />
          <div className="flex flex-wrap items-center gap-3 border-t border-slate-100 pt-5">
            <button type="submit" className="min-h-11 rounded-xl bg-teal-700 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-teal-800 disabled:opacity-50">
              {busy ? "Saving..." : "Save preferences"}
            </button>
            <span className="text-xs text-slate-500">Saving replaces all preferences shown here.</span>
          </div>
        </fieldset>
      </form>
    </section>
  )
}

export default PreferencesForm
