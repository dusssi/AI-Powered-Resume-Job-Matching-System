import { useState } from "react"

export default function useDraftHistory(initialDesign = {}, initialTemplateId = "") {
  const [history, setHistory] = useState({ past: [], present: { sections: [], header: { name: "", contact_lines: [] }, confirmedFacts: [], summaryState: { summary: null, needsInput: [] }, design: initialDesign, templateId: initialTemplateId }, future: [] })
  const update = transform => setHistory(h => ({ past: [...h.past, h.present].slice(-50), present: transform(h.present), future: [] }))
  const setSections = value => update(current => {
    const sections = typeof value === "function" ? value(current.sections) : value
    const confirmedFacts = current.confirmedFacts.filter(fact => fact.origin !== "ai_review"
      || sections.some(section => section.items.some(item => item.text === fact.text)))
    return { ...current, sections, confirmedFacts, design: { ...current.design, section_order: [] } }
  })
  const resetSections = (sections, summaryState = { summary: null, needsInput: [] }, header = { name: "", contact_lines: [] }) => setHistory(h => ({ past: [], present: { ...h.present, sections, header, summaryState }, future: [] }))
  const setHeader = value => update(current => ({ ...current, header: typeof value === "function" ? value(current.header) : value }))
  const setDesign = value => update(current => ({ ...current, design: typeof value === "function" ? value(current.design) : value }))
  const setTemplateId = templateId => update(current => ({ ...current, templateId }))
  const changeDesign = (templateId, design) => update(current => ({ ...current, templateId, design }))
  const setConfirmedFacts = value => update(current => ({ ...current, confirmedFacts: typeof value === "function" ? value(current.confirmedFacts) : value }))
  const applyGeneration = (sections, additions, summaryState, generatedHeader) => update(current => ({ ...current, sections,
    header: current.header?.name ? current.header : (generatedHeader || current.header),
    ...(summaryState ? { summaryState } : {}),
    confirmedFacts: [...current.confirmedFacts, ...additions].filter((fact, index, all) => all.findIndex(other => other.text === fact.text && other.section === fact.section) === index),
  }))
  const undo = () => setHistory(h => h.past.length ? { past: h.past.slice(0, -1), present: h.past.at(-1), future: [h.present, ...h.future] } : h)
  const redo = () => setHistory(h => h.future.length ? { past: [...h.past, h.present], present: h.future[0], future: h.future.slice(1) } : h)
  return { ...history.present, setSections, resetSections, setHeader, setDesign, setTemplateId, changeDesign, setConfirmedFacts, applyGeneration, undo, redo, canUndo: !!history.past.length, canRedo: !!history.future.length }
}
