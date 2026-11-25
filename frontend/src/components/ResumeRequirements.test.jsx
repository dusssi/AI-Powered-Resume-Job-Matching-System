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
