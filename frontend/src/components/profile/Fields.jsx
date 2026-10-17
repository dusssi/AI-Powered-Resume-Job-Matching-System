import { displayOption } from "../../utils/profileForms"

const inputClasses = "block w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 shadow-sm outline-none transition placeholder:text-slate-400 focus:border-teal-700 focus:ring-2 focus:ring-teal-100 disabled:cursor-not-allowed disabled:bg-slate-100"

export function Field({
  id, label, value, onChange, type = "text", required = false, maxLength,
  placeholder, hint, error, options = [], rows = 3, min, max, step,
  disabled = false, autoComplete, inputRef, emptyLabel,
}) {
  const describedBy = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(" ") || undefined
  const props = {
    id, value, onChange, required, disabled, placeholder, maxLength, ref: inputRef,
    "aria-invalid": Boolean(error), "aria-describedby": describedBy,
    className: inputClasses,
  }

  let control
  if (type === "textarea" || type === "tags") {
    control = <textarea {...props} rows={rows} />
  } else if (type === "select") {
    control = (
      <select {...props}>
        <option value="">{emptyLabel || (required ? "Choose an option" : "Not specified")}</option>
        {options.map((option) => {
          const optionValue = typeof option === "string" ? option : option.value
          const text = typeof option === "string" ? displayOption(option) : option.label
          return <option key={optionValue} value={optionValue}>{text}</option>
        })}
      </select>
    )
  } else {
    control = <input {...props} type={type} min={min} max={max} step={step} autoComplete={autoComplete} />
  }

  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block text-sm font-semibold text-slate-800">
        {label}{required && <span className="ml-1 text-teal-700" aria-label="required">*</span>}
      </label>
      {control}
      {hint && <p id={`${id}-hint`} className="text-xs leading-5 text-slate-500">{hint}</p>}
      {error && <p id={`${id}-error`} className="text-sm text-red-700">{error}</p>}
    </div>
  )
}

export function CheckboxField({ id, label, checked, onChange, hint, disabled = false }) {
  return (
    <div>
      <label htmlFor={id} className="flex cursor-pointer items-start gap-3 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-3 text-sm text-slate-800">
        <input id={id} type="checkbox" checked={checked} onChange={onChange} disabled={disabled}
          className="mt-0.5 size-4 shrink-0 accent-teal-700" />
        <span><span className="font-medium">{label}</span>
          {hint && <span className="mt-0.5 block text-xs leading-5 text-slate-500">{hint}</span>}
        </span>
      </label>
    </div>
  )
}

export function ChoiceGroup({ id, legend, options, selected, onToggle, hint }) {
  return (
    <fieldset className="space-y-2" aria-describedby={hint ? `${id}-hint` : undefined}>
      <legend className="text-sm font-semibold text-slate-800">{legend}</legend>
      {hint && <p id={`${id}-hint`} className="text-xs text-slate-500">{hint}</p>}
      <div className="flex flex-wrap gap-2">
        {options.map((option) => (
          <label key={option} className="inline-flex cursor-pointer items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 focus-within:ring-2 focus-within:ring-teal-200 has-[:checked]:border-teal-700 has-[:checked]:bg-teal-50 has-[:checked]:text-teal-900">
            <input type="checkbox" name={id} value={option}
              checked={selected.includes(option)} onChange={() => onToggle(option)}
              className="size-4 accent-teal-700" />
            {displayOption(option)}
          </label>
        ))}
      </div>
    </fieldset>
  )
}

export function FormErrors({ errors }) {
  if (!Object.values(errors).some(Boolean)) return null
  return <p role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-medium text-red-800">
    Please check the highlighted fields before saving.
  </p>
}
