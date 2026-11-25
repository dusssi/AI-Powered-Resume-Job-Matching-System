import process from 'node:process'
import {test,expect} from '@playwright/test'

test('real provider complete structured resume generation and reviewed export',async({page})=>{
 test.skip(process.env.E2E_LIVE_AI!=='1','Requires explicitly enabled provider credentials')
 test.setTimeout(240000)
 await page.goto('/login')
 await page.getByLabel('Email').fill('candidate@example.com')
 await page.getByLabel('Password',{exact:true}).fill('Example-password-123')
 await page.getByRole('button',{name:'Sign in',exact:true}).click()
 await expect(page).not.toHaveURL(/\/login/)
 await page.goto('/resume-ai')
 await page.getByLabel('Job description',{exact:true}).fill('Backend developer required: Python, FastAPI, REST APIs, PostgreSQL, Docker, Kubernetes and CI/CD. Build reliable backend services. Retain only actual candidate qualifications.')
 const generated=page.waitForResponse(r=>r.url().endsWith('/resume-versions/generate'),{timeout:150000})
 await page.getByRole('button',{name:'Generate AI-Optimized Resume',exact:true}).click()
 const response=await generated
 expect(response.status(),await response.text()).toBe(200)
 const body=await response.json()
 expect(body.source).toBe('ai')
 expect(body.sections.some(s=>/summary/i.test(s.heading))).toBe(true)
 expect(body.sections.some(s=>/project/i.test(s.heading))).toBe(true)
 const generatedText=body.sections.flatMap(s=>s.items.map(i=>i.text)).join(' ')
 expect(generatedText).not.toMatch(/PostgreSQL|Docker|Kubernetes|CI\/CD/i)
 const builder=page.getByRole('region',{name:'Generative resume builder'})
 const confirmations=builder.getByRole('checkbox',{name:/I confirm every claim/})
 for(let i=0;i<await confirmations.count();i++) await confirmations.nth(i).check()
 await builder.getByRole('button',{name:'Use reviewed generated content'}).click()
 await expect(page.getByRole('region',{name:'Resume template studio'})).toBeVisible()
 await page.getByLabel('Saved version name').fill('Complete AI generated resume')
 const saved=page.waitForResponse(r=>r.url().endsWith('/resume-versions')&&r.request().method()==='POST')
 await page.getByRole('button',{name:'Save named version',exact:true}).click()
 const save=await saved
 expect(save.status(),await save.text()).toBe(201)
 const version=await save.json()
 expect(version.content.unsupported_count).toBe(0)
 const row=page.getByRole('listitem').filter({hasText:'Complete AI generated resume'})
 page.once('dialog',dialog=>dialog.accept())
 await row.getByRole('button',{name:'Candidate approve',exact:true}).click()
 for(const format of ['PDF','DOCX']) {
  const download=page.waitForEvent('download')
  await row.getByRole('button',{name:`Export ${format}`,exact:true}).click()
  expect((await download).suggestedFilename()).toMatch(new RegExp(`\\.${format.toLowerCase()}$`))
 }
})
