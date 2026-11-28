import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import ExtractedResumeReview from './ExtractedResumeReview'

describe('extracted fact confirmation', () => {
  it('requires renewed confirmation after an edit and preserves the source', () => {
    const extraction = { sections: [{ heading: 'Education', items: [{text:'BSc 2024', source_line:2, dates:['2024']}]}] }
    const confirm = vi.fn()
    render(<ExtractedResumeReview extraction={extraction} onConfirm={confirm} />)
    fireEvent.click(screen.getByText('Review and correct extracted fields'))
    const checkbox = screen.getAllByRole('checkbox')[1]
    fireEvent.click(checkbox)
    fireEvent.change(screen.getByLabelText('Extracted fact 1'), {target:{value:'BSc 2025'}})
    expect(checkbox.checked).toBe(false)
    fireEvent.click(screen.getByText('Use confirmed facts'))
    expect(confirm).toHaveBeenLastCalledWith([], null)
    fireEvent.click(checkbox)
    fireEvent.click(screen.getByText('Use confirmed facts'))
    expect(confirm).toHaveBeenLastCalledWith([{section:'Education',text:'BSc 2025',confirmed:true}], null)
    expect(extraction.sections[0].items[0].text).toBe('BSc 2024')
  })

  it('requires explicit contact confirmation and invalidates it after editing', () => {
    const confirm = vi.fn()
    const extraction = {
      sections: [],
      emails: ['source@example.test'],
      phones: ['+1 555 0100'],
      links: ['https://example.test/profile'],
    }
    render(<ExtractedResumeReview extraction={extraction} onConfirm={confirm} />)
    fireEvent.click(screen.getByText('Review and correct extracted fields'))
    fireEvent.change(screen.getByLabelText('Extracted contact detail 1'), {
      target: { value: 'candidate@example.test' },
    })
    const checkbox = screen.getByLabelText('I confirm these contact details are accurate and want them in my next draft.')
    fireEvent.click(checkbox)
    fireEvent.click(screen.getByText('Use confirmed facts'))
    expect(confirm).toHaveBeenLastCalledWith([], [
      'candidate@example.test',
      '+1 555 0100',
      'https://example.test/profile',
    ])

    fireEvent.change(screen.getByLabelText('Extracted contact detail 1'), {
      target: { value: 'edited@example.test' },
    })
    expect(checkbox.checked).toBe(false)
    fireEvent.click(screen.getByText('Use confirmed facts'))
    expect(confirm).toHaveBeenLastCalledWith([], null)
    expect(extraction.emails).toEqual(['source@example.test'])
  })
})
