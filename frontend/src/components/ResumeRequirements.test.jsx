import { render, screen, fireEvent, waitFor } from "@testing-library/react"
import { it, expect, vi } from "vitest"
import ResumeRequirements from "./ResumeRequirements"
import { analyzeResumeRequirements } from "../services/api"
vi.mock("../services/api",()=>({analyzeResumeRequirements:vi.fn()}))
const sections=[{heading:"Skills",items:[{text:"Python"}]}]
const context={sourceResumeId:1,jobDescription:"Python required"}
it("shows real coverage and invalidates the report after editing",async()=>{
 analyzeResumeRequirements.mockResolvedValue({requirements:[{name:"Python",importance:"required",status:"present",job_excerpts:["Python required"],evidence:[],reason:"Supported"}],original_coverage:{percent:50},current_coverage:{percent:100,matched:1,total:1},methodology:"Internal indicator"})
 const {rerender}=render(<ResumeRequirements context={context} sections={sections}/> )
 fireEvent.click(screen.getByRole("button",{name:"Analyze job requirements"}))
 expect(await screen.findByText(/Current visible supported coverage: 100%/)).toBeTruthy()
 rerender(<ResumeRequirements context={context} sections={[{heading:"Skills",items:[{text:"SQL"}]}]}/> )
 expect(screen.getByRole("status").textContent).toContain("Analyze again")
 expect(screen.queryByText(/Current visible supported coverage/)).not.toBeTruthy()
})
it("keeps failures recoverable without changing content",async()=>{
 analyzeResumeRequirements.mockRejectedValue(new Error("Resolve unsupported statements"))
 render(<ResumeRequirements context={context} sections={sections}/> )
 fireEvent.click(screen.getByRole("button",{name:"Analyze job requirements"}))
 expect((await screen.findByRole("alert")).textContent).toContain("Resolve unsupported statements")
 await waitFor(()=>expect(screen.getByRole("button").disabled).toBe(false))
})

it("records a candidate-confirmed supporting fact for a missing requirement", async()=>{
 analyzeResumeRequirements.mockResolvedValue({requirements:[{name:"PostgreSQL",importance:"required",status:"not_evidenced",job_excerpts:["PostgreSQL required"],evidence:[],reason:"No evidence"}],original_coverage:{percent:0},current_coverage:{percent:0,matched:0,total:1},methodology:"Internal indicator"})
 const onConfirmFact=vi.fn()
 render(<ResumeRequirements context={context} sections={sections} onConfirmFact={onConfirmFact}/>)
 fireEvent.click(screen.getByRole("button",{name:"Analyze job requirements"}))
 fireEvent.change(await screen.findByLabelText("Supporting statement for PostgreSQL"),{target:{value:"Built reporting services with PostgreSQL-backed SQL queries."}})
 fireEvent.click(screen.getByRole("button",{name:"I have this skill"}))
 expect(onConfirmFact).toHaveBeenCalledWith(expect.objectContaining({section:"Skills & Interests",confirmed:true,candidate_status:"has_skill",text:expect.stringContaining("PostgreSQL")}))
})

it("persists a missing response without asserting a qualification and supports semantic rows", async()=>{
  analyzeResumeRequirements.mockResolvedValue({
    requirements:[],
    original_coverage:{percent:0},
    current_coverage:{percent:0,matched:0,total:0},
    methodology:"Internal indicator",
    semantic_status:"ai",
    semantic_requirements:[{name:"Docker",category:"technology",importance:"required",job_excerpt:"Docker required",status:"requires_confirmation",recommended_action:"Confirm"}],
  })
  const onConfirmFact=vi.fn()
  render(<ResumeRequirements context={context} sections={sections} onConfirmFact={onConfirmFact}/>)
  fireEvent.click(screen.getByRole("button",{name:"Analyze job requirements"}))
  fireEvent.click(await screen.findByRole("button",{name:"I do not have this skill"}))
  expect(onConfirmFact).toHaveBeenCalledWith(expect.objectContaining({candidate_status:"missing",confirmed:true,text:"No verified Docker experience"}))
})
