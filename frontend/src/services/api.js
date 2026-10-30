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
