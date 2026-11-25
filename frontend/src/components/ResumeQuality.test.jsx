import { render, screen } from '@testing-library/react'
import { it, expect } from 'vitest'
import ResumeQuality from './ResumeQuality'
it('shows measurable completeness and separates missing job terms from qualifications', () => {
  render(<ResumeQuality sections={[{heading:'Skills',items:[{text:'Python'}]}]} design={{hidden_sections:['Skills']}} analysis={{dimensions:{required_terms:{missing:['AWS']},job_keywords:{matched:['Python']}}}} />)
  expect(screen.getByText(/1 of 4 common sections/)).toBeTruthy()
  expect(screen.getByText(/not a verified employer ATS score/)).toBeTruthy()
  expect(screen.getByText(/AWS/)).toBeTruthy()
})

