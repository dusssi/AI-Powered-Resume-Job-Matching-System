import { apiUrl } from "./apiConfig"
import { notifySessionExpired } from "./authService"

async function request(path, { method = "GET", headers = {}, body, errorMessage, authenticated = true } = {}) {
  let response
  try { response = await fetch(apiUrl(path), { method, headers, ...(body !== undefined ? { body } : {}) }) }
  catch { throw new Error("Unable to reach the server. Check your connection and try again.") }
  const text = await response.text()
  let data = null
  if (text) { try { data = JSON.parse(text) } catch { data = null } }
  if (!response.ok) {
    if (response.status === 401 && authenticated) notifySessionExpired()
    throw new Error((data && data.detail) || errorMessage || `The request failed (${response.status}). Please try again.`)
  }
  return data
}

export async function bootstrapSupabaseUser(accessToken, name = "") {
  return request("/auth/supabase/bootstrap", { method:"POST", headers:{"Content-Type":"application/json", Authorization:`Bearer ${accessToken}`}, body:JSON.stringify({name}), errorMessage:"Could not link your account to CareerMatch AI.", authenticated:false })
}
export async function getCurrentUser() {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to view your account.")
  return request("/auth/me", { headers:{Authorization:`Bearer ${token}`}, errorMessage:"Failed to load your account." })
}
export async function uploadResume(file) {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to upload a resume.")
  const formData = new FormData(); formData.append("file", file)
  return request("/resumes/upload", {method:"POST",headers:{Authorization:`Bearer ${token}`},body:formData,errorMessage:"Resume upload failed"})
}
export async function getMatchedJobs(resumeId, topK = 5) {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to view job matches.")
  return request(`/jobs/match/${resumeId}?top_k=${topK}`, {headers:{Authorization:`Bearer ${token}`},errorMessage:"Failed to fetch matched jobs"})
}
export async function getResume(resumeId) {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to view this resume.")
  return request(`/resumes/${resumeId}`, {headers:{Authorization:`Bearer ${token}`},errorMessage:"Failed to fetch resume details"})
}
export async function getMyResumes() {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to view your resumes.")
  return request("/resumes/my", {headers:{Authorization:`Bearer ${token}`},errorMessage:"Failed to fetch resumes"})
}


export async function getResumeReview(resumeId) {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to review this resume.")
  return request(`/resumes/${resumeId}/review`, {headers:{Authorization:`Bearer ${token}`},errorMessage:"Failed to load resume source for review"})
}

export async function getResumeVersions(sourceResumeId) {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to view resume versions.")
  return request(`/resume-versions?source_resume_id=${encodeURIComponent(sourceResumeId)}`, {headers:{Authorization:`Bearer ${token}`},errorMessage:"Failed to load saved resume versions"})
}

export async function saveResumeVersion(sourceResumeId, payload) {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to save a resume version.")
  return request(`/resume-versions?source_resume_id=${encodeURIComponent(sourceResumeId)}`, {method:"POST",headers:{Authorization:`Bearer ${token}`,"Content-Type":"application/json"},body:JSON.stringify(payload),errorMessage:"Failed to save this resume version"})
}

export async function getResumeDraftPreview(resumeId) {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to preview a resume draft.")
  return request(`/resume-versions/preview/${encodeURIComponent(resumeId)}`, {headers:{Authorization:`Bearer ${token}`},errorMessage:"Failed to structure resume source"})
}

export async function checkResumeDraftClaims(resumeId, text) {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to check resume claims.")
  return request(`/resume-versions/claim-check/${encodeURIComponent(resumeId)}`, {method:"POST",headers:{Authorization:`Bearer ${token}`,"Content-Type":"application/json"},body:JSON.stringify({text}),errorMessage:"Failed to review draft claims"})
}


export async function downloadResumeVersion(sourceVersionId, format) {
  if (!["pdf", "docx"].includes(format)) throw new Error("Choose PDF or DOCX export.")
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to export a resume.")
  let response
  try {
    response = await fetch(apiUrl(`/resume-versions/${encodeURIComponent(sourceVersionId)}/export/${format}`), {
      headers: { Authorization: `Bearer ${token}` },
    })
  } catch {
    throw new Error("Unable to reach the server. Check your connection and try again.")
  }
  if (!response.ok) {
    let detail = ""
    try { detail = (await response.json()).detail || "" } catch { /* response may not be JSON */ }
    if (response.status === 401) notifySessionExpired()
    throw new Error(detail || `Resume export failed (${response.status}).`)
  }
  const blob = await response.blob()
  const disposition = response.headers.get("Content-Disposition") || ""
  const filename = disposition.match(/filename="?([^";]+)"?/i)?.[1] || `resume-version-${sourceVersionId}.${format}`
  const objectUrl = URL.createObjectURL(blob)
  const anchor = document.createElement("a")
  anchor.href = objectUrl
  anchor.download = filename
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  URL.revokeObjectURL(objectUrl)
}


export async function getResumeExportQuality(versionId, format = "pdf") {
  if (!["pdf", "docx"].includes(format)) throw new Error("Choose PDF or DOCX quality review.")
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to review an export.")
  return request(
    `/resume-versions/${encodeURIComponent(versionId)}/quality?export_format=${format}`,
    { headers: { Authorization: `Bearer ${token}` }, errorMessage: "Failed to inspect resume export quality" },
  )
}
