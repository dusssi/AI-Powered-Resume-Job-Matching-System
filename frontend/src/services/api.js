import { authFetch } from "./authFetch"
import { apiUrl } from "./apiConfig"
import { notifySessionExpired } from "./authService"

/**
 * Turn an error body into a readable sentence.
 *
 * FastAPI returns `detail` as a string for handled errors but as an array for
 * 422 validation failures; stringifying the array produced "[object Object]".
 */
function describeError(data, fallback, status) {
  const detail = data && data.detail
  if (typeof detail === "string" && detail.trim()) return detail
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] || {}
    const field = Array.isArray(first.loc) ? first.loc[first.loc.length - 1] : ""
    const message = typeof first.msg === "string" ? first.msg : ""
    if (message) return field ? `${field}: ${message}` : message
  }
  return fallback || `The request failed (${status}). Please try again.`
}

async function request(path, { method = "GET", headers = {}, body, errorMessage, authenticated = true } = {}) {
  let response
  try { response = await authFetch(apiUrl(path), { method, headers, ...(body !== undefined ? { body } : {}) }) }
  catch { throw new Error("Unable to reach the server. Check your connection and try again.") }
  const text = await response.text()
  let data = null
  if (text) { try { data = JSON.parse(text) } catch { data = null } }
  if (!response.ok) {
    if (response.status === 401 && authenticated) notifySessionExpired()
    throw new Error(describeError(data, errorMessage, response.status))
  }
  return data
}

export async function registerUser({ name, email, password, role, recruiterInvitation }) {
  return request("/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, email, password, ...(role ? { role } : {}),
      ...(recruiterInvitation ? { recruiter_invitation: recruiterInvitation } : {}) }),
    errorMessage: "Registration failed.",
    authenticated: false,
  })
}
export async function loginUser({ email, password }) {
  return request("/auth/session", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
    errorMessage: "Login failed.",
    authenticated: false,
  })
}
export async function getCurrentUser() {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to view your account.")
  return request("/auth/me", { headers:{Authorization:`Bearer ${token}`}, errorMessage:"Failed to load your account." })
}
export async function logoutUser() {
  const token = localStorage.getItem("access_token")
  if (token === "cookie-session") {
    return request("/auth/logout", { method: "POST", headers: { Authorization: `Bearer ${token}` } })
  }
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
export async function getJobDetails(externalId, resumeId) {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to view this job description.")
  return request(
    `/jobs/${encodeURIComponent(externalId)}/details?resume_id=${Number(resumeId)}`,
    {
      headers: { Authorization: `Bearer ${token}` },
      errorMessage: "Failed to load the job description",
    }
  )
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

function copilotRequest(path, options = {}) {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to use Career Copilot.")
  return request(path, {
    ...options,
    headers: { ...(options.headers || {}), Authorization: `Bearer ${token}` },
    errorMessage: options.errorMessage || "Career Copilot request failed.",
  })
}

export async function getCopilotConversations() {
  return copilotRequest("/copilot/conversations")
}

export async function createCopilotConversation(title = "New conversation") {
  return copilotRequest("/copilot/conversations", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title }),
  })
}

export async function getCopilotConversation(conversationId, { limit = 50, beforeId = null } = {}) {
  const params = new URLSearchParams({ limit: String(limit) })
  if (beforeId) params.set("before_id", String(beforeId))
  return copilotRequest(`/copilot/conversations/${conversationId}?${params.toString()}`)
}

export async function deleteCopilotConversation(conversationId) {
  return copilotRequest(`/copilot/conversations/${conversationId}`, {
    method: "DELETE",
  })
}

export async function sendCopilotMessage(conversationId, message) {
  return copilotRequest("/copilot/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ conversation_id: conversationId, message }),
  })
}

export async function analyzeResumeATS({ resumeId, resumeText, jobDescription }) {
  const body = {
    job_description: jobDescription,
    ...(resumeId ? { resume_id: Number(resumeId) } : { resume_text: resumeText }),
  }
  return copilotRequest("/ats/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    errorMessage: "ATS analysis failed.",
  })
}

function resumeVersionRequest(path, options = {}) {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to edit resume versions.")
  return request(path, {
    ...options,
    headers: { ...(options.headers || {}), Authorization: `Bearer ${token}` },
    errorMessage: options.errorMessage || "Resume version request failed.",
  })
}

export async function previewResumeDraft({
  sourceResumeId,
  jobDescription,
  inputMode = "source_resume",
  targetRole = "",
  targetDomain = "",
  confirmedFacts,
}) {
  const body = {
    source_resume_id: Number(sourceResumeId),
    input_mode: inputMode,
    ...(confirmedFacts?.length ? { confirmed_facts: confirmedFacts } : {}),
    ...(jobDescription ? { job_description: jobDescription } : {}),
    ...(targetRole ? { target_role: targetRole } : {}),
    ...(targetDomain ? { target_domain: targetDomain } : {}),
  }
  return resumeVersionRequest("/resume-versions/preview", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  })
}

export async function generateOptimizedResume({sourceResumeId,jobDescription,inputMode,targetRole,targetDomain,confirmedFacts,scope,action,targetCompany}) {
  return resumeVersionRequest("/resume-versions/generate", {
    method:"POST", headers:{"Content-Type":"application/json"},
    body:JSON.stringify({source_resume_id:Number(sourceResumeId),input_mode:inputMode,
      ...(jobDescription?{job_description:jobDescription}:{}), ...(targetRole?{target_role:targetRole}:{}),
      ...(targetDomain?{target_domain:targetDomain}:{}),confirmed_facts:confirmedFacts||[],
      scope:scope||null,action,target_company:targetCompany||null}),
  })
}

export async function analyzeResumeRequirements({ sourceResumeId, jobDescription, inputMode, targetRole, targetDomain, sections, confirmedFacts, design }) {
  return resumeVersionRequest("/resume-versions/requirements", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ source_resume_id: Number(sourceResumeId), input_mode: inputMode,
      ...(confirmedFacts?.length ? { confirmed_facts: confirmedFacts } : {}),
      ...(jobDescription ? { job_description: jobDescription } : {}),
      ...(targetRole ? { target_role: targetRole } : {}),
      ...(targetDomain ? { target_domain: targetDomain } : {}), sections, design }),
  })
}

export async function requestResumeSuggestions({ sourceResumeId, jobDescription, inputMode, targetRole, targetDomain, sections, confirmedFacts }) {
  return resumeVersionRequest("/resume-versions/suggestions", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ source_resume_id: Number(sourceResumeId), input_mode: inputMode,
      ...(confirmedFacts?.length ? { confirmed_facts: confirmedFacts } : {}),
      ...(jobDescription ? { job_description: jobDescription } : {}),
      ...(targetRole ? { target_role: targetRole } : {}),
      ...(targetDomain ? { target_domain: targetDomain } : {}), sections }),
  })
}

export async function updateResumeVersion(versionId, { sections, variantName, summaryText, templateId, design, header }) {
  return resumeVersionRequest(`/resume-versions/${versionId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      sections,
      ...(variantName ? { variant_name: variantName } : {}),
      ...(summaryText ? { summary_text: summaryText } : {}),
      ...(templateId ? { template_id: templateId } : {}),
      ...(design ? { design } : {}),
      ...(header ? { header } : {}),
    }),
  })
}

export async function deleteResumeVersion(versionId) {
  return resumeVersionRequest(`/resume-versions/${versionId}`, { method: "DELETE" })
}

function parseAdjustments(value) {
  if (!value) return []
  try {
    const parsed = JSON.parse(value)
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

async function binaryResumeRequest(path, options = {}) {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to preview resumes.")
  let response
  try {
    response = await authFetch(apiUrl(path), {
      ...options,
      headers: { ...(options.headers || {}), Authorization: `Bearer ${token}` },
    })
  } catch {
    throw new Error("Unable to reach the server. Check your connection and try again.")
  }
  if (!response.ok) {
    if (response.status === 401) notifySessionExpired()
    let data
    try { data = JSON.parse(await response.text()) } catch { data = null }
    const detail = data && data.detail
    const message = typeof detail === "string"
      ? detail
      : (detail && (detail.message || detail.status)) || "Could not render the resume PDF."
    const error = new Error(message)
    if (detail && typeof detail === "object") error.details = detail
    throw error
  }
  return {
    blob: await response.blob(),
    sha256: response.headers.get("X-Resume-Sha256") || "",
    pages: Number(response.headers.get("X-Resume-Pages") || "1") || 1,
    tier: Number(response.headers.get("X-Resume-Tier") || "1") || 1,
    adjustments: parseAdjustments(response.headers.get("X-Resume-Adjustments")),
    summarySource: response.headers.get("X-Resume-Summary-Source") || "deterministic",
  }
}

export async function previewResumePdf({
  sourceResumeId,
  jobDescription,
  inputMode = "source_resume",
  targetRole = "",
  targetDomain = "",
  sections,
  templateId, design, confirmedFacts, header,
}) {
  return binaryResumeRequest("/resume-versions/preview.pdf", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      source_resume_id: Number(sourceResumeId),
      input_mode: inputMode,
    ...(confirmedFacts?.length ? { confirmed_facts: confirmedFacts } : {}),
      ...(jobDescription ? { job_description: jobDescription } : {}),
      ...(targetRole ? { target_role: targetRole } : {}),
      ...(targetDomain ? { target_domain: targetDomain } : {}),
      ...(sections ? { sections } : {}),
      ...(templateId ? { template_id: templateId } : {}),
      ...(design ? { design } : {}),
      ...(header ? { header } : {}),
    }),
  })
}

export async function previewVersionPdf(versionId) {
  return binaryResumeRequest(`/resume-versions/${versionId}/preview.pdf`)
}

export async function previewOriginalResume(resumeId) {
  return binaryResumeRequest(`/resumes/${Number(resumeId)}/file`)
}

export async function listResumeVersions(sourceResumeId) {
  return resumeVersionRequest(`/resume-versions?source_resume_id=${Number(sourceResumeId)}`)
}

export async function saveResumeVersion({
  sourceResumeId,
  jobDescription,
  variantName,
  sections,
  templateId = "classic_professional",
  design,
  inputMode = "source_resume",
  targetRole = "",
  targetDomain = "",
  confirmedFacts,
  header,
}) {
  return resumeVersionRequest("/resume-versions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      source_resume_id: Number(sourceResumeId),
      input_mode: inputMode,
    ...(confirmedFacts?.length ? { confirmed_facts: confirmedFacts } : {}),
      ...(jobDescription ? { job_description: jobDescription } : {}),
      ...(targetRole ? { target_role: targetRole } : {}),
      ...(targetDomain ? { target_domain: targetDomain } : {}),
      variant_name: variantName,
      sections,
      template_id: templateId,
      ...(design ? { design } : {}),
      ...(header ? { header } : {}),
    }),
  })
}

export async function approveResumeVersion(versionId, confirmReviewedStatements = false) {
  return resumeVersionRequest(`/resume-versions/${versionId}/approve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ confirm_reviewed_statements: confirmReviewedStatements }),
  })
}

export async function downloadResumeVersion(versionId, format) {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to export resume versions.")
  let response
  try {
    response = await authFetch(apiUrl(`/resume-versions/${versionId}/export/${format}`), {
      headers: { Authorization: `Bearer ${token}` },
    })
  } catch {
    throw new Error("Unable to reach the server. Check your connection and try again.")
  }
  if (!response.ok) {
    const data = await response.json().catch(() => null)
    if (response.status === 401) notifySessionExpired()
    throw new Error(data?.detail || "Resume export failed.")
  }
  const blob = await response.blob()
  const filename = response.headers.get("content-disposition")?.match(/filename="([^"]+)"/)?.[1]
  const url = URL.createObjectURL(blob)
  const link = document.createElement("a")
  link.href = url
  link.download = filename || `resume-version.${format}`
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

function applicationRequest(path, options = {}) {
  const token = localStorage.getItem("access_token")
  if (!token) throw new Error("You must be logged in to manage applications.")
  return request(path, {
    ...options,
    headers: { ...(options.headers || {}), Authorization: `Bearer ${token}` },
    errorMessage: options.errorMessage || "Application request failed.",
  })
}

export async function getMyApplications() {
  return applicationRequest("/applications")
}

export async function getAvailableJobs(filters = {}) {
  const params = new URLSearchParams()
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== null && String(value).trim()) {
      params.set(key, String(value))
    }
  })
  return applicationRequest(
    `/applications/available-jobs${params.size ? `?${params.toString()}` : ""}`
  )
}

export async function getAvailableJobDetails(postingId) {
  return applicationRequest(`/applications/available-jobs/${Number(postingId)}`)
}

export async function createApplication(payload) {
  return applicationRequest("/applications", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  })
}

export async function updateMyApplication(applicationId, payload) {
  return applicationRequest(`/applications/${applicationId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  })
}

export async function getRecruiterApplications() {
  return applicationRequest("/recruiter/applications")
}

export async function previewRecruiterApplicationResume(applicationId) {
  return binaryResumeRequest(`/recruiter/applications/${Number(applicationId)}/resume`)
}

export async function updateRecruiterApplication(applicationId, status) {
  return applicationRequest(`/recruiter/applications/${applicationId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status }),
  })
}
