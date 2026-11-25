import { useState } from 'react'

export default function ExtractedResumeReview({extraction,onConfirm}) {
  const [rows,setRows]=useState(()=>extraction.sections.flatMap(section=>section.items.map(item=>({...item,section:section.heading,confirmed:false}))))
  const [message,setMessage]=useState('')
  function update(index,field,value){setRows(values=>values.map((row,i)=>i===index?{...row,[field]:value,...(field==='text'||field==='section'?{confirmed:false}:{})}:row));setMessage('')}
  return <details className="mt-5 rounded-xl border border-ink-200 p-4"><summary className="cursor-pointer font-semibold">Review and correct extracted fields</summary>
    <p className="my-3 text-sm text-ink-600">{extraction.disclosure} Corrections you confirm are saved as user-confirmed facts, not verified source excerpts. The uploaded file stays unchanged. Generate a new draft to include these facts.</p>
    <p className="mb-3 text-xs text-ink-600">Contact details: {[...(extraction.emails||[]),...(extraction.phones||[]),...(extraction.links||[])].join(' · ') || 'No unambiguous contact fields detected.'}</p>
    <div className="max-h-96 space-y-3 overflow-auto">{rows.map((row,index)=><div key={index} className="rounded-lg border border-ink-200 p-3">
      <label className="text-xs">Section<input aria-label={`Extracted section ${index+1}`} className="studio-control" value={row.section} onChange={e=>update(index,'section',e.target.value)} /></label>
      <label className="text-xs">Extracted fact<textarea aria-label={`Extracted fact ${index+1}`} className="studio-control" value={row.text} onChange={e=>update(index,'text',e.target.value)} /></label>
      <p className="my-2 text-xs text-ink-600">Source line {row.source_line || 'new user entry'} · {row.dates?.length?`Date mentions: ${row.dates.join(', ')}`:'No date inferred'}</p>
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={row.confirmed} onChange={e=>update(index,'confirmed',e.target.checked)} />I confirm this fact and section are accurate.</label>
    </div>)}</div>
    <div className="mt-3 flex flex-wrap gap-3"><button type="button" className="min-h-11 rounded-lg border border-ink-300 px-4 text-sm" onClick={()=>setRows(values=>[...values,{section:'Custom section',text:'',confirmed:false}])}>Add a fact or custom section</button><button type="button" className="min-h-11 rounded-lg bg-brand-700 px-4 text-sm text-white" onClick={()=>{const facts=rows.filter(row=>row.confirmed&&row.text.trim()&&row.section.trim()).map(({section,text})=>({section,text,confirmed:true}));onConfirm(facts);setMessage(`${facts.length} user-confirmed facts selected for the next draft.`)}}>Use confirmed facts</button></div>
    {message&&<p role="status" className="mt-2 text-sm">{message}</p>}
  </details>
}
