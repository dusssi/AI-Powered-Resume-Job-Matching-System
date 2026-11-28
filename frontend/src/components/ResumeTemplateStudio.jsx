import { useState } from "react"

import { STUDIO_TEMPLATES, DEFAULT_DESIGN } from "../utils/resumeTemplates"
const families = {sans:"Arial, sans-serif",serif:"Caladea, Georgia, serif",mono:"'Courier New', monospace"}

export default function ResumeTemplateStudio({templateId, design, onDesign, sections, onSections, onEdit, name="Resume", contacts=[], header, onHeader, serverPreview}) {
  const [zoom, setZoom] = useState(70)
  const [dragged, setDragged] = useState(null)
  const template=STUDIO_TEMPLATES.find(t=>t[0]===templateId)
  const settings={...DEFAULT_DESIGN,...design}
  const documentName=header?.name || name
  const documentContacts=header?.contact_lines ?? contacts
  const change=(key,value)=>onDesign(templateId,{...settings,[key]:value})
  const changeHeader=(key,value)=>onHeader?.({...header,name:header?.name ?? name,contact_lines:header?.contact_lines ?? contacts,[key]:value})
  const changeContact=(index,value)=>{
    const updated=[...documentContacts]
    updated[index]=value
    onHeader?.({...header,name:header?.name ?? name,contact_lines:updated})
  }
  function move(from,to) {
    if(from===null || from===to || to<0 || to>=sections.length) return
    const updated=[...sections]; const [item]=updated.splice(from,1);updated.splice(to,0,item)
    onSections(updated);setDragged(null)
  }
  function moveItem(sectionIndex, from, to) {
    if (to < 0 || to >= sections[sectionIndex].items.length) return
    onSections(sections.map((section, index) => {
      if (index !== sectionIndex) return section
      const items = [...section.items]
      const [item] = items.splice(from, 1)
      items.splice(to, 0, item)
      return {...section, items}
    }))
  }
  return <section aria-label="Resume template studio" className="studio-workspace">
    <aside className="studio-panel">
      <nav aria-label="Editor navigation" className="mb-4 flex flex-wrap gap-2 text-xs font-semibold text-brand-800">
        <a href="#studio-content" className="rounded-lg border border-brand-200 px-3 py-3">Edit content</a>
        <a href="#studio-preview" className="rounded-lg border border-brand-200 px-3 py-3">Preview</a>
        <a href="#resume-versions" className="rounded-lg border border-brand-200 px-3 py-3">Versions & downloads</a>
      </nav>
      <details className="mb-5 rounded-xl border border-ink-200 p-3" open>
        <summary className="cursor-pointer text-sm font-semibold">Personal details</summary>
        <p className="my-2 text-xs text-ink-600">These user-edited header details are included in preview, saved drafts and exports.</p>
        <label className="block text-xs">Name
          <input aria-label="Resume name" className="studio-control" maxLength="120" value={header?.name ?? name} onChange={event=>changeHeader('name',event.target.value)} />
        </label>
        <div className="mt-2 space-y-2">
          {documentContacts.map((line,index)=><div key={index} className="flex items-end gap-2">
            <label className="min-w-0 flex-1 text-xs">Contact detail {index+1}
              <input aria-label={`Contact detail ${index+1}`} className="studio-control" maxLength="200" value={line} onChange={event=>changeContact(index,event.target.value)} />
            </label>
            <button type="button" className="min-h-11 px-2 text-xs underline" aria-label={`Remove contact detail ${index+1}`} onClick={()=>onHeader?.({...header,name:header?.name ?? name,contact_lines:documentContacts.filter((_,row)=>row!==index)})}>Remove</button>
          </div>)}
        </div>
        {documentContacts.length<3&&<button type="button" className="mt-2 min-h-11 text-xs font-semibold text-brand-700 underline" onClick={()=>onHeader?.({...header,name:header?.name ?? name,contact_lines:[...documentContacts,'']})}>Add contact detail</button>}
      </details>
      <details className="mb-5" open>
        <summary className="cursor-pointer text-sm font-semibold">Section order</summary>
        <ol aria-label="Reorder resume sections" className="mt-2 space-y-1">
          {sections.map((section,index)=><li key={section.heading} data-section-order={index} className={`rounded-lg border px-2 ${dragged===index?'border-brand-700 bg-brand-50':'border-ink-200'}`} onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();move(dragged,index)}}>
            <button type="button" draggable onDragStart={e=>{e.dataTransfer.setData('text/plain',String(index));e.dataTransfer.effectAllowed='move';setDragged(index)}} onDragEnd={()=>setDragged(null)} aria-label={`Reorder ${section.heading}`} className="min-h-11 w-full cursor-grab text-left text-xs font-medium active:cursor-grabbing">⠿ {section.heading}</button>
          </li>)}
        </ol>
        <p className="mt-2 text-xs text-ink-600">Drag this compact outline, or use Up/Down beside each editable section.</p>
      </details>
      <h3 className="text-lg font-semibold">Template & design</h3>
      <p className="my-2 text-xs text-ink-600">Nine professional templates, including two-column and sidebar layouts. Text remains selectable and in reading order.</p>
      <div className="grid grid-cols-2 gap-2" aria-label="Template gallery">
        {STUDIO_TEMPLATES.map(([id,title,color,font,style])=><button type="button" key={id} aria-pressed={templateId===id} onClick={()=>onDesign(id,{...settings,accent:color,font_family:font})} className={`rounded-xl border p-2 text-left ${templateId===id?'border-brand-700 bg-brand-50':'border-ink-200 bg-white'}`}>
          <div aria-hidden="true" className="studio-thumbnail" style={{fontFamily:families[font],borderLeft:style==='sidebar'?`4px solid #${color}`:undefined,borderTop:style==='banner'?`5px solid #${color}`:undefined}}><strong style={{color:`#${color}`}}>{name}</strong>{sections.slice(0,3).map(s=><div key={s.heading}><b style={{color:`#${color}`}}>{s.heading}</b><p>{s.items[0]?.text || ""}</p></div>)}</div>
          <span className="mt-1 block text-xs font-semibold">{title}</span><span className="text-[10px] text-ink-600">ATS-friendly structure</span>
        </button>)}
      </div>
      <button type="button" className="mt-3 min-h-11 text-sm font-semibold text-brand-800 underline" onClick={()=>onDesign(templateId,{...DEFAULT_DESIGN,accent:template?.[2]||DEFAULT_DESIGN.accent,font_family:template?.[3]||DEFAULT_DESIGN.font_family})}>Reset template design</button>
      <div className="mt-5 grid gap-3 text-sm">
        <label>Font<select aria-label="Resume font" value={settings.font_family} onChange={e=>change('font_family',e.target.value)} className="studio-control"><option value="sans">Arial / Sans serif</option><option value="serif">Caladea / Serif</option><option value="mono">Courier / Monospace</option></select></label>
        <label>Accent color<input aria-label="Accent color" type="color" value={`#${settings.accent}`} onChange={e=>change('accent',e.target.value.slice(1))} className="studio-control" /></label>
        <label>Font size<input aria-label="Resume font size" type="number" min="9" max="14" step=".5" value={settings.font_size} onChange={e=>change('font_size',Number(e.target.value))} className="studio-control" /></label>
        <label>Line spacing<input aria-label="Line spacing" type="number" min="1.1" max="1.8" step=".05" value={settings.line_spacing} onChange={e=>change('line_spacing',Number(e.target.value))} className="studio-control" /></label>
        <label>Margins (pt)<input aria-label="Resume margins" type="number" min="28" max="72" value={settings.margin} onChange={e=>change('margin',Number(e.target.value))} className="studio-control" /></label>
        <label>Sidebar color<input aria-label="Sidebar color" type="color" value={`#${settings.sidebar_color}`} onChange={e=>change('sidebar_color',e.target.value.slice(1))} className="studio-control" /></label>
        <label>Sidebar width (pt)<input aria-label="Sidebar width" type="number" min="120" max="220" value={settings.sidebar_width} onChange={e=>change('sidebar_width',Number(e.target.value))} className="studio-control" /></label>
        <label>Page size<select aria-label="Page size" value={settings.page_size} onChange={e=>change('page_size',e.target.value)} className="studio-control"><option>A4</option><option>Letter</option></select></label>
        <label>Layout<select aria-label="Page layout" value={settings.layout} onChange={e=>change('layout',e.target.value)} className="studio-control"><option value="multi_page">Multiple pages · preserve content</option><option value="one_page">One page · report overflow</option></select></label>
      </div>
    </aside>
    <section id="studio-content" className="studio-panel scroll-mt-24" aria-label="Editable resume sections">
      <h3 className="text-lg font-semibold">Your content</h3><p className="my-2 text-xs text-ink-600">Drag section handles or use Move up/down. New statements remain unverified until supported by your source or profile. Hidden sections stay in the saved draft.</p>
      {sections.map((section,si)=><fieldset key={`${section.heading}-${si}`} className="my-4 min-w-0 rounded-xl border border-ink-200 p-3" onDragOverCapture={e=>e.preventDefault()} onDropCapture={e=>{e.preventDefault();e.stopPropagation();move(dragged,si)}}>
        <legend className="px-1 font-semibold">{section.heading}</legend>
        <div className="mb-2 flex flex-wrap gap-2 text-xs">
          <button type="button" draggable onDragStart={e=>{e.dataTransfer.setData('text/plain',String(si));e.dataTransfer.effectAllowed='move';setDragged(si)}} aria-label={`Drag ${section.heading}`} className="min-h-11 px-2">⠿ Drag</button>
          <button type="button" disabled={si===0} onClick={()=>move(si,si-1)} aria-label={`Move ${section.heading} up`} className="min-h-11 px-2 disabled:opacity-40">↑ Up</button>
          <button type="button" disabled={si===sections.length-1} onClick={()=>move(si,si+1)} aria-label={`Move ${section.heading} down`} className="min-h-11 px-2 disabled:opacity-40">↓ Down</button>
          <label className="flex items-center gap-1"><input type="checkbox" checked={!settings.hidden_sections.includes(section.heading)} onChange={e=>change('hidden_sections',e.target.checked?settings.hidden_sections.filter(h=>h!==section.heading):[...settings.hidden_sections,section.heading])} />Show in export</label>
        </div>
        <label className="mb-2 flex min-h-11 items-center gap-2 text-xs">Column assignment
          <select aria-label={`${section.heading} column assignment`} value={settings.column_assignment?.[section.heading] || (/(skills|education|certification)/i.test(section.heading) ? "left" : "right")} onChange={e=>change('column_assignment',{...settings.column_assignment,[section.heading]:e.target.value})} className="studio-control max-w-36">
            <option value="left">Left / sidebar</option><option value="right">Main content</option>
          </select>
        </label>
        {section.items.map((item,ii)=><div key={ii} className="mb-3"><textarea aria-label={`${section.heading} draft item ${ii+1}`} className="studio-control" rows="3" value={item.text} onChange={e=>onEdit(si,ii,e.target.value)} /><div className="flex flex-wrap justify-between gap-2"><div className="flex gap-2"><button type="button" className="min-h-11 text-xs" disabled={ii===0} aria-label={`Move ${section.heading} item ${ii+1} up`} onClick={()=>moveItem(si,ii,ii-1)}>Up</button><button type="button" className="min-h-11 text-xs" disabled={ii===section.items.length-1} aria-label={`Move ${section.heading} item ${ii+1} down`} onClick={()=>moveItem(si,ii,ii+1)}>Down</button></div><details className="text-xs text-ink-600"><summary>Source evidence</summary>{(item.evidence||[]).map((ev,i)=><blockquote key={i}>{ev.excerpt}</blockquote>)}<p>{item.support_status||'Requires server validation'}</p></details><button type="button" className="min-h-11 text-xs underline" disabled={section.items.length===1} onClick={()=>onSections(sections.map((s,i)=>i===si?{...s,items:s.items.filter((_,j)=>j!==ii)}:s))} aria-label={`Remove ${section.heading} item ${ii+1}`}>Remove</button></div></div>)}
        <button type="button" className="min-h-11 text-sm font-semibold text-brand-700" onClick={()=>onSections(sections.map((s,i)=>i===si?{...s,items:[...s.items,{text:'',support_status:'unverified',evidence:[]}]}:s))}>Add {section.heading} item</button>
      </fieldset>)}
    </section>
    <section id="studio-preview" className="studio-panel scroll-mt-24" aria-label="Live template preview">
      <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-semibold">Live layout</h3><label className="text-xs">Zoom <select aria-label="Preview zoom" value={zoom} onChange={e=>setZoom(Number(e.target.value))}>{[50,70,85,100].map(v=><option key={v} value={v}>{v}%</option>)}</select></label></div>
      <p className="my-2 text-xs text-ink-600">{template?.[1]||'Legacy reference template'} · {settings.page_size}. Refresh server preview to verify exact pagination before approval.</p>
      {serverPreview}
      <details className="mt-4" open={!serverPreview}><summary className="mb-3 cursor-pointer text-sm font-semibold">Instant text layout · approximate pagination</summary>
      <div className="overflow-auto rounded-lg bg-ink-100 p-3"><article className="studio-sheet" style={{width:settings.page_size==='A4'?595:612,minHeight:settings.page_size==='A4'?842:792,zoom:zoom/100,padding:settings.margin,fontFamily:families[settings.font_family],fontSize:settings.font_size,lineHeight:settings.line_spacing,borderTop:template?.[4]==='banner'?`12px solid #${settings.accent}`:undefined,borderLeft:template?.[4]==='sidebar'?`6px solid #${settings.accent}`:undefined}}>
        {template?.[4]!=='elegant_sidebar'&&<><h4 style={{fontSize:23,color:`#${settings.accent}`,fontWeight:700}}>{documentName}</h4>{documentContacts.map((line,i)=><p key={i}>{line}</p>)}</>}
        {template?.[4]==='executive_columns'||template?.[4]==='elegant_sidebar' ? (() => {
          const visible=sections.filter(s=>!settings.hidden_sections.includes(s.heading))
          const left=visible.filter(s=>settings.column_assignment?.[s.heading] ? settings.column_assignment[s.heading]==='left' : /(skills|education|certification)/i.test(s.heading))
          const right=visible.filter(s=>!left.includes(s))
          const sidebarColor=parseInt(settings.sidebar_color,16)
          const sidebarText=((sidebarColor>>16)*0.2126+((sidebarColor>>8)&255)*0.7152+(sidebarColor&255)*0.0722)<145?'#fff':'#222'
          const isSidebar=template?.[4]==='elegant_sidebar'
          return <div style={{display:'grid',gridTemplateColumns:`${settings.sidebar_width}px 1fr`,gap:18,marginTop:14}}>
            <aside style={{paddingRight:10,borderRight:template?.[4]==='executive_columns'?`1px solid #${settings.accent}`:undefined,background:isSidebar?`#${settings.sidebar_color}`:undefined,color:isSidebar?sidebarText:undefined,padding:isSidebar?10:0}}>
              {isSidebar&&documentContacts.map((line,i)=><p key={`contact-${i}`} style={{overflowWrap:'anywhere'}}>{line}</p>)}
              {left.map(s=><section key={s.heading} style={{marginTop:12}}><h5 style={{fontSize:settings.font_size+1,fontWeight:700,color:isSidebar?sidebarText:`#${settings.accent}`}}>{s.heading}</h5>{s.items.map((item,i)=><p key={i} style={{marginTop:4,whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{item.text}</p>)}</section>)}
            </aside>
            <div>{isSidebar&&<h4 style={{fontSize:23,color:`#${settings.accent}`,fontWeight:700}}>{documentName}</h4>}{right.map(s=><section key={s.heading} style={{marginTop:12}}><h5 style={{fontSize:settings.font_size+1,fontWeight:700,color:`#${settings.accent}`,borderBottom:`1px solid #${settings.accent}`}}>{s.heading}</h5>{s.items.map((item,i)=><p key={i} style={{marginTop:4,whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{item.text}</p>)}</section>)}</div>
          </div>
        })() : sections.filter(s=>!settings.hidden_sections.includes(s.heading)).map(s=><section key={s.heading} style={{marginTop:14}}><h5 style={{fontSize:settings.font_size+1,fontWeight:700,color:`#${settings.accent}`,borderBottom:template?.[4]==='minimal'?0:`1px solid #${settings.accent}`}}>{s.heading}</h5>{s.items.map((item,i)=><p key={i} style={{marginTop:4,whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{item.text}</p>)}</section>)}
      </article></div></details>
    </section>
  </section>
}
