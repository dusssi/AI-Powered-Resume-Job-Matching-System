import { useEffect, useRef, useState } from "react"
import { generateOptimizedResume } from "../services/api"

export default function ResumeGenerator({context,sections,onApply}) {
  const [result,setResult]=useState(null), [busy,setBusy]=useState(false), [error,setError]=useState("")
  const [scope,setScope]=useState(""), [action,setAction]=useState("Optimize for target JD")
  const [company,setCompany]=useState("")
  const snapshot=JSON.stringify({context,sections,scope,action,company})
  const latest=useRef(snapshot)
  useEffect(()=>{latest.current=snapshot},[snapshot])
  async function generate() {
    const requested=snapshot
    setBusy(true);setError("")
    try {
      const response=await generateOptimizedResume({...context,scope,action,targetCompany:company})
      if(latest.current===requested) setResult({...response,snapshot:requested,sections:response.sections.map(s=>({...s,items:s.items.map(item=>({...item,selected:true,confirmed:false}))}))})
    } catch(err) {if(latest.current===requested)setError(err.message)}
    finally {setBusy(false)}
  }
  function edit(si,ii,values) {setResult(current=>({...current,sections:current.sections.map((s,i)=>i===si?{...s,items:s.items.map((item,j)=>j===ii?{...item,...values}:item)}:s)}))}
  const stale=result&&result.snapshot!==snapshot
  const selected=result?.sections.flatMap(s=>s.items.filter(i=>i.selected))||[]
  const ready=selected.length>0&&selected.every(i=>!i.requires_confirmation||i.confirmed)
  return <section aria-label="Generative resume builder" className="my-5 rounded-2xl border border-brand-300 bg-white p-5">
    <h3 className="text-lg font-semibold">AI-optimized resume</h3>
    <p className="my-2 text-sm text-ink-600">Generate a complete structured resume or rewrite one section using the configured external AI provider. Review citations and confirm the accuracy of semantic rewrites. Unconfirmed content cannot pass approval.</p>
    <div className="grid gap-3 sm:grid-cols-3">
      <label className="text-sm">Generation scope<select className="studio-control" value={scope} onChange={e=>setScope(e.target.value)}><option value="">Complete resume</option>{sections.map(s=><option key={s.heading}>{s.heading}</option>)}</select></label>
      <label className="text-sm">Writing action<select className="studio-control" value={action} onChange={e=>setAction(e.target.value)}>{['Optimize for target JD','Rewrite professionally','Make concise','Expand with supported information','Generate alternative wording'].map(value=><option key={value}>{value}</option>)}</select></label>
      <label className="text-sm">Target company (optional)<input className="studio-control" value={company} maxLength={120} onChange={e=>setCompany(e.target.value)}/></label>
    </div>
    <button type="button" className="mt-4 min-h-11 rounded-xl bg-brand-700 px-5 text-sm font-semibold text-white disabled:opacity-50" disabled={busy||!context.sourceResumeId||(context.inputMode==='source_resume'&&context.jobDescription.trim().length<30)} onClick={generate}>{busy?'Generating and validating resume...':scope?'Generate selected section':'Generate AI-Optimized Resume'}</button>
    {error&&<p role="alert" className="mt-3 text-sm text-rose-800">{error}</p>}
    {stale&&<p role="status" className="mt-3">Your source, job or draft changed. Generate again before applying this proposal.</p>}
    {result&&!stale&&<div className="mt-4 space-y-4">
      <p className="text-sm">{result.disclosure}</p><p className="text-sm">{result.excluded.length} uncited claims excluded.</p>
      {result.sections.map((section,si)=><fieldset key={section.heading} className="rounded-xl border border-ink-200 p-4"><legend className="px-2 font-semibold">{section.heading}</legend>{section.items.map((item,ii)=><article key={ii} className="mb-5">
        <label className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" checked={item.selected} onChange={e=>edit(si,ii,{selected:e.target.checked})}/>Include {section.heading} proposal {ii+1}</label>
        <div className="grid gap-3 md:grid-cols-2"><div><h4 className="text-sm font-semibold">Original supporting evidence</h4><p className="whitespace-pre-wrap text-sm">{item.original}</p></div><label className="text-sm font-semibold">Generated {section.heading} proposal {ii+1}<textarea className="studio-control font-normal" rows={4} value={item.text} onChange={e=>edit(si,ii,{text:e.target.value,requires_confirmation:true,confirmed:false})}/></label></div>
        <p className="my-2 text-xs">{item.generation_status==='original_preserved'?'Original retained: the AI omitted this section or its proposed claims failed validation.':item.requires_confirmation?'Semantic rewrite: factual equivalence requires your review.':'Existing source-equivalence validation passed.'}</p>
        {item.requires_confirmation&&<label className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" checked={item.confirmed} onChange={e=>edit(si,ii,{confirmed:e.target.checked})}/>I confirm every claim in {section.heading} proposal {ii+1} is accurate. Record my confirmation separately from source evidence.</label>}
      </article>)}</fieldset>)}
      <div className="flex flex-wrap gap-3"><button type="button" disabled={!ready||selected.some(i=>!i.text.trim())} className="min-h-11 rounded-lg bg-brand-700 px-4 text-white disabled:opacity-50" onClick={()=>{onApply(result.sections.map(s=>({...s,items:s.items.filter(i=>i.selected)})).filter(s=>s.items.length),scope,result.header);setResult(null)}}>Use reviewed generated content</button><button type="button" className="min-h-11 rounded-lg border border-ink-300 px-4" onClick={()=>setResult(null)}>Reject generated content</button></div>
    </div>}
  </section>
}
