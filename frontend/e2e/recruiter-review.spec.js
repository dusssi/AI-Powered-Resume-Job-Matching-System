import { test, expect } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

test('recruiter ranking, candidate review and persisted shortlist are accessible', async ({ page }) => {
  test.setTimeout(120000)
  await page.goto('/login')
  await page.getByLabel('Email').fill('recruiter@example.com')
  await page.getByLabel('Password', {exact:true}).fill('Example-password-123')
  await page.getByRole('button',{name:'Sign in',exact:true}).click()
  await expect(page).toHaveURL(/\/recruiter/)
  await page.getByRole('button',{name:'Post a job',exact:true}).first().click()
  await page.getByLabel('Job title',{exact:true}).fill('Synthetic accessibility review role')
  await page.getByLabel('Job description',{exact:true}).fill('Build Python APIs with FastAPI and SQL.')
  await page.getByLabel('Required skills',{exact:true}).fill('Python')
  const created=page.waitForResponse(r=>r.url().endsWith('/recruiter/jobs') && r.request().method()==='POST')
  await page.getByRole('button',{name:'Publish job',exact:true}).click()
  const response=await created
  expect(response.status()).toBe(201)
  const job=await response.json()
  await page.goto(`/recruiter/jobs/${job.id}`)
  await expect(page.getByRole('link',{name:'View full profile',exact:true}).first()).toBeVisible({timeout:60000})
  const scan=async()=>{
    expect((await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa']).analyze()).violations.map(v=>({id:v.id,nodes:v.nodes.map(n=>n.target)}))).toEqual([])
  }
  await scan()
  await page.getByRole('link',{name:'View full profile',exact:true}).first().click()
  await page.getByLabel('Review note',{exact:true}).fill('Synthetic review: confirm API project details at interview.')
  await page.getByRole('button',{name:'Add to shortlist',exact:true}).click()
  await expect(page.getByRole('button',{name:'Save review',exact:true})).toBeVisible()
  await page.reload()
  await expect(page.getByLabel('Review note',{exact:true})).toHaveValue('Synthetic review: confirm API project details at interview.')
  await page.setViewportSize({width:390,height:844})
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
  await scan()
  await page.goto(`/recruiter/jobs/${job.id}?tab=shortlist`)
  await expect(page.getByText('Synthetic review: confirm API project details at interview.')).toBeVisible()
  await scan()
})
