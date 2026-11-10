import { apiUrl } from "./apiConfig"
import { notifySessionExpired } from "./authService"

async function request(path, { method = "GET", headers = {}, body, errorMessage, authenticated = true, signal } = {}) {
  let response
  try { response = await fetch(apiUrl(path), { method, headers, ...(body !== undefined ? { body } : {}), ...(signal ? { signal } : {}) }) }
  catch (error) {
    if (error?.name === "AbortError") throw error
    throw new Error("Unable to reach the server. Check your connection and try again.", { cause: error })
  }
  const text = await response.text()
  let data = null
  if (text) { try { data = JSON.parse(text) } catch { data = null } }
  if (!response.ok) {
    if (response.status === 401 && authenticated) notifySessionExpired()
    throw new Error((data && data.detail) || errorMessage || `The request failed (${response.status}). Please try again.`)
  }
  return data
}

export async function registerUser(payload) {
  return request("/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    errorMessage: "Registration failed.",
    authenticated: false,
  })
}

export async function loginUser(payload) {
  return request("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    errorMessage: "Login failed.",
    authenticated: false,
  })
}
export function requestPasswordReset(email) {
  return request("/auth/password-reset/request", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email }),
    authenticated: false,
    errorMessage: "Password reset request failed.",
  })
}
export function confirmPasswordReset(token, newPassword) {
  return request("/auth/password-reset/confirm", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token, new_password: newPassword }),
    authenticated: false,
    errorMessage: "Password reset failed.",
  })
}
export async function logoutUser() {
  const token = localStorage.getItem("access_token")
  if (!token) return null
  return request("/auth/logout", {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    errorMessage: "Sign out could not be confirmed by the server.",
  })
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
export function getResumeEvidence(resumeId) { return candidateApi(`/resumes/${encodeURIComponent(resumeId)}/facts`) }
export function retryResumeEvidenceExtraction(resumeId) { return candidateApi(`/resumes/${encodeURIComponent(resumeId)}/facts/extract`, { method: "POST" }) }
export function reviewResumeFact(factId, payload) { return candidateApi(`/resumes/facts/${encodeURIComponent(factId)}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) }) }
export function resolveResumeConflict(resumeId, conflictId, payload) { return candidateApi(`/resumes/${encodeURIComponent(resumeId)}/conflicts/${encodeURIComponent(conflictId)}/resolve`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) }) }

async function candidateApi(path, options = {}) {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to continue.")
  return request(path, { ...options, headers: { Authorization: `Bearer ${token}`, ...(options.headers || {}) } })
}

export function previewResumeDraft(payload) {
  return candidateApi("/resume-versions/preview", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) })
}
export function saveResumeVersion(payload) {
  return candidateApi("/resume-versions", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) })
}
export function listResumeVersions(resumeId) { return candidateApi(`/resume-versions?source_resume_id=${encodeURIComponent(resumeId)}`) }
export function approveResumeVersion(id, confirmReviewedStatements) {
  return candidateApi(`/resume-versions/${id}/approve`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ confirm_reviewed_statements: confirmReviewedStatements }) })
}
export function getCandidateApplications(filters = {}) {
  const params = new URLSearchParams()
  if (filters.status) params.set("status", filters.status)
  if (filters.q) params.set("q", filters.q)
  if (filters.limit) params.set("limit", filters.limit)
  if (filters.offset) params.set("offset", filters.offset)
  if (filters.includeArchived) params.set("include_archived", "true")
  const suffix = params.toString() ? `?${params.toString()}` : ""
  return candidateApi(`/applications${suffix}`)
}
export function getOpenApplicationJobs() { return candidateApi("/applications/jobs") }
export function saveCandidateOpportunity({ jobPostingId, externalJobId, notes }) {
  return candidateApi("/applications/save", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...(jobPostingId ? { job_posting_id: jobPostingId } : {}), ...(externalJobId ? { external_job_id: externalJobId } : {}), ...(notes !== undefined ? { notes } : {}) }) })
}
export function unsaveCandidateOpportunity(applicationId) {
  return candidateApi(`/applications/${encodeURIComponent(applicationId)}/unsave`, { method: "POST" })
}
export function applyToSavedOpportunity(applicationId, resumeVersionId) {
  return candidateApi(`/applications/${encodeURIComponent(applicationId)}/apply`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ resume_version_id: resumeVersionId }) })
}
export function submitCandidateApplication(resumeVersionId, status = "applied") {
  return candidateApi("/applications", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ resume_version_id: resumeVersionId, status }) })
}
export function updateCandidateApplication(applicationId, updates) {
  return candidateApi(`/applications/${encodeURIComponent(applicationId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(updates),
  })
}
export function updateCandidateProfileConsent(applicationId, enabled) {
  return candidateApi(`/applications/${encodeURIComponent(applicationId)}/profile-consent`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ enabled }),
  })
}
export function archiveCandidateApplication(applicationId) {
  return candidateApi(`/applications/${encodeURIComponent(applicationId)}/archive`, { method: "POST" })
}
export function listRecruiterApplications(jobPostingId) {
  return candidateApi(`/recruiter/applications?job_posting_id=${encodeURIComponent(jobPostingId)}`)
}
export function updateRecruiterApplication(id, status) {
  return candidateApi(`/recruiter/applications/${id}/status`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ status }) })
}
export async function downloadResumeVersion(id, format) {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to export a resume.")
  let response
  try { response = await fetch(apiUrl(`/resume-versions/${id}/export/${format}`), { headers: { Authorization: `Bearer ${token}` } }) }
  catch { throw new Error("Unable to reach the server. Check your connection and try again.") }
  if (!response.ok) {
    const data = await response.json().catch(() => null)
    if (response.status === 401) notifySessionExpired()
    throw new Error(data?.detail || "Resume export failed.")
  }
  return response.blob()
}

function copilotRequest(path, options = {}) {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to use Career Copilot.")
  return request(path, { ...options, headers: { Authorization: `Bearer ${token}`, ...(options.headers || {}) } })
}

export async function getCopilotConversations() {
  return copilotRequest("/copilot/conversations", { errorMessage: "Failed to load chat history." })
}

export async function getCopilotConversation(id) {
  return copilotRequest(`/copilot/conversations/${id}`, { errorMessage: "Failed to load this conversation." })
}

export async function deleteCopilotConversation(id) {
  return copilotRequest(`/copilot/conversations/${id}`, { method: "DELETE", errorMessage: "Failed to delete this conversation." })
}

export async function sendCopilotMessage(message, conversationId = null) {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to use Career Copilot.")
  return request("/copilot/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ message, ...(conversationId ? { conversation_id: conversationId } : {}) }),
    errorMessage: "Career Copilot couldn't respond. Please try again.",
  })
}


export function getResumeExportQuality(versionId, format = "pdf") {
  if (!["pdf", "docx"].includes(format)) {
    throw new Error("Choose PDF or DOCX quality review.")
  }
  return candidateApi(
    `/resume-versions/${encodeURIComponent(versionId)}/quality?export_format=${format}`,
  )
}
