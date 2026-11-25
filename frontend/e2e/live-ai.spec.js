import process from "node:process"
import { test, expect } from "@playwright/test"

test("live synthetic AI review, acceptance, history and approved export", async ({ page }) => {
  test.skip(process.env.E2E_LIVE_AI !== "1", "Requires explicitly enabled real model credentials")
  test.setTimeout(120000)
  await page.goto("/login")
  await page.getByLabel("Email").fill("candidate@example.com")
  await page.getByLabel("Password", { exact: true }).fill("Example-password-123")
  await page.getByRole("button", { name: "Sign in", exact: true }).click()
  await expect(page).not.toHaveURL(/\/login/)
  await page.goto("/resume-ai")
  await expect(page.getByRole("combobox", { name: "Resume", exact: true })).toHaveValue("1")
  await page.getByLabel("Job description", { exact: true }).fill("Python developer building reliable APIs with FastAPI and SQL.")
  await page.getByRole("button", { name: "Preview draft", exact: true }).click()
  const response = page.waitForResponse(r => r.url().endsWith("/resume-versions/suggestions"))
  await page.getByRole("button", { name: "Generate AI suggestions", exact: true }).click()
  const result = await response
  expect(result.status()).toBe(200)
  const body = await result.json()
  expect(body.source).toBe("ai")
  expect(body.suggestions.length).toBeGreaterThan(0)
  const proposal = body.suggestions[0]
  const region = page.getByRole("region", { name: "Live draft text preview" })
  await page.getByRole("button", { name: "Accept suggestion", exact: true }).first().click()
  await expect(region).toContainText(proposal.improved)
  await page.getByRole("button", { name: "Undo edit", exact: true }).click()
  await expect(region).toContainText(proposal.original)
  await page.getByRole("button", { name: "Redo edit", exact: true }).click()
  await expect(region).toContainText(proposal.improved)
  await page.getByLabel("Saved version name").fill("Live synthetic AI validation")
  await page.getByRole("button", { name: "Save named version", exact: true }).click()
  page.once("dialog", dialog => dialog.accept())
  await page.getByRole("button", { name: "Candidate approve", exact: true }).click()
  for (const format of ["PDF", "DOCX"]) {
    const download = page.waitForEvent("download")
    await page.getByRole("button", { name: `Export ${format}`, exact: true }).click()
    expect((await download).suggestedFilename()).toMatch(new RegExp(`\\.${format.toLowerCase()}$`))
  }
})
