import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import ExtractedResumeReview from './ExtractedResumeReview'

describe('extracted fact confirmation', () => {
  it('requires renewed confirmation after an edit and preserves the source', () => {
    const extraction = { sections: [{ heading: 'Education', items: [{text:'BSc 2024', source_line:2, dates:['2024']}]}] }
    const confirm = vi.fn()
    render(<ExtractedResumeReview extraction={extraction} onConfirm={confirm} />)
    fireEvent.click(screen.getByText('Review and correct extracted fields'))
    const checkbox = screen.getByRole('checkbox')
    fireEvent.click(checkbox)
    fireEvent.change(screen.getByLabelText('Extracted fact 1'), {target:{value:'BSc 2025'}})
    expect(checkbox.checked).toBe(false)
    fireEvent.click(screen.getByText('Use confirmed facts'))
    expect(confirm).toHaveBeenLastCalledWith([])
    fireEvent.click(checkbox)
    fireEvent.click(screen.getByText('Use confirmed facts'))
    expect(confirm).toHaveBeenLastCalledWith([{section:'Education',text:'BSc 2025',confirmed:true}])
    expect(extraction.sections[0].items[0].text).toBe('BSc 2024')
  })
})
