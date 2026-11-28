import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import ResumeTemplateStudio from './ResumeTemplateStudio'
import { DEFAULT_DESIGN } from '../utils/resumeTemplates'
const sections=[{heading:'Skills',items:[{text:'C, C++, Kotlin, SQL'}]},{heading:'Experience',items:[{text:'Built APIs.'}]}]
function setup(){const onDesign=vi.fn(),onSections=vi.fn(),onEdit=vi.fn();render(<ResumeTemplateStudio templateId="modern_professional" design={DEFAULT_DESIGN} sections={sections} onDesign={onDesign} onSections={onSections} onEdit={onEdit} name="Test Candidate" />);return {onDesign,onSections,onEdit}}
describe('resume template studio',()=>{
 it('selects six functional templates without modifying content',()=>{const {onDesign,onSections}=setup();fireEvent.click(screen.getByRole('button',{name:/Executive Blue/}));expect(onDesign).toHaveBeenCalledWith('executive_blue',expect.objectContaining({accent:'203864'}));expect(onSections).not.toHaveBeenCalled()})
 it('offers distinct executive, ATS and sidebar layouts',()=>{setup();expect(screen.getByRole('button',{name:/Executive Two-Column/})).toBeTruthy();expect(screen.getByRole('button',{name:/Professional Single-Column ATS/})).toBeTruthy();expect(screen.getByRole('button',{name:/Elegant Professional Sidebar/})).toBeTruthy()})
 it('moves complete sections and changes design independently',()=>{const {onSections,onDesign}=setup();fireEvent.click(screen.getByLabelText('Move Skills down'));expect(onSections).toHaveBeenCalledWith([sections[1],sections[0]]);fireEvent.change(screen.getByLabelText('Page size'),{target:{value:'Letter'}});expect(onDesign).toHaveBeenLastCalledWith('modern_professional',expect.objectContaining({page_size:'Letter'}))})
 it('edits individual items and retains hidden section content',()=>{const {onEdit,onSections,onDesign}=setup();fireEvent.change(screen.getByLabelText('Skills draft item 1'),{target:{value:'C, C++, SQL'}});expect(onEdit).toHaveBeenCalledWith(0,0,'C, C++, SQL');fireEvent.click(screen.getAllByLabelText('Show in export')[0]);expect(onDesign).toHaveBeenCalledWith('modern_professional',expect.objectContaining({hidden_sections:['Skills']}));expect(onSections).not.toHaveBeenCalled()})
})

it('edits structured name and contact details through the draft callback',()=>{
 const onHeader=vi.fn()
 render(<ResumeTemplateStudio templateId="modern_professional" design={DEFAULT_DESIGN} sections={sections} onDesign={vi.fn()} onSections={vi.fn()} onEdit={vi.fn()} header={{name:"Test Candidate",contact_lines:["old@example.test"]}} onHeader={onHeader} />)
 fireEvent.change(screen.getByLabelText('Resume name'),{target:{value:'New Candidate'}})
 expect(onHeader).toHaveBeenLastCalledWith({name:'New Candidate',contact_lines:['old@example.test']})
 fireEvent.change(screen.getByLabelText('Contact detail 1'),{target:{value:'new@example.test'}})
 expect(onHeader).toHaveBeenLastCalledWith({name:'Test Candidate',contact_lines:['new@example.test']})
 fireEvent.click(screen.getByRole('button',{name:'Add contact detail'}))
 expect(onHeader).toHaveBeenLastCalledWith({name:'Test Candidate',contact_lines:['old@example.test','']})
})

it('restores template defaults without changing resume content',()=>{
 const {onDesign,onSections}=setup()
 fireEvent.click(screen.getByRole('button',{name:'Reset template design'}))
 expect(onDesign).toHaveBeenCalledWith('modern_professional',DEFAULT_DESIGN)
 expect(onSections).not.toHaveBeenCalled()
})
it('reorders entries with their evidence and leaves other sections intact',()=>{
 const first={text:'Built APIs.',evidence:[{excerpt:'Built APIs.'}],support_status:'source_match'}
 const second={text:'Used SQL.',evidence:[{excerpt:'Used SQL.'}],support_status:'user_confirmed'}
 const onSections=vi.fn()
 render(<ResumeTemplateStudio templateId="modern_professional" design={DEFAULT_DESIGN} sections={[{heading:'Experience',items:[first,second]},sections[0]]} onDesign={vi.fn()} onSections={onSections} onEdit={vi.fn()} />)
 fireEvent.click(screen.getByLabelText('Move Experience item 1 down'))
 expect(onSections).toHaveBeenCalledWith([{heading:'Experience',items:[second,first]},sections[0]])
})
