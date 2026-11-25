import { render,screen,fireEvent } from '@testing-library/react'
import { it,expect,vi } from 'vitest'
import ResumeGenerator from './ResumeGenerator'
import {generateOptimizedResume} from '../services/api'
vi.mock('../services/api',()=>({generateOptimizedResume:vi.fn()}))
const context={sourceResumeId:1,inputMode:'source_resume',jobDescription:'Python and FastAPI backend developer needed.'}
const proposal={sections:[{heading:'Professional Summary',items:[{text:'Python backend developer building APIs.',original:'Built Python APIs.',evidence:[{text:'Built Python APIs.'}],requires_confirmation:true}]}],excluded:[],header:{name:'Synthetic'}}
it('requires explicit fact confirmation, resetting it after edits',async()=>{
 generateOptimizedResume.mockResolvedValue(proposal)
 const onApply=vi.fn()
 render(<ResumeGenerator context={context} sections={[]} onApply={onApply}/>)
 fireEvent.click(screen.getByText('Generate AI-Optimized Resume'))
 const apply=await screen.findByText('Use reviewed generated content')
 expect(apply.disabled).toBe(true)
 fireEvent.click(screen.getByLabelText(/I confirm every claim/))
 expect(apply.disabled).toBe(false)
 fireEvent.change(screen.getByLabelText('Generated Professional Summary proposal 1'),{target:{value:'Python developer working on backend APIs.'}})
 expect(apply.disabled).toBe(true)
 fireEvent.click(screen.getByLabelText(/I confirm every claim/))
 fireEvent.click(apply)
 expect(onApply).toHaveBeenCalledWith(expect.any(Array),'',proposal.header)
})
it('rejects a generated proposal without changing the editor',async()=>{
 generateOptimizedResume.mockResolvedValue(proposal)
 const onApply=vi.fn()
 render(<ResumeGenerator context={context} sections={[]} onApply={onApply}/>)
 fireEvent.click(screen.getByText('Generate AI-Optimized Resume'))
 fireEvent.click(await screen.findByText('Reject generated content'))
 expect(onApply).not.toHaveBeenCalled()
})
it('preserves the draft when generation fails',async()=>{
 generateOptimizedResume.mockRejectedValue(new Error('Provider unavailable'))
 const onApply=vi.fn()
 render(<ResumeGenerator context={context} sections={[]} onApply={onApply}/>)
 fireEvent.click(screen.getByText('Generate AI-Optimized Resume'))
 expect((await screen.findByRole('alert')).textContent).toContain('Provider unavailable')
 expect(onApply).not.toHaveBeenCalled()
})
