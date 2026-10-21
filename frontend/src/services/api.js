import { apiUrl } from "./apiConfig"
import { notifySessionExpired } from "./authService"


// Shared request helper with defensive response handling.
//
// The body is read as text first so that empty responses, HTML
// error pages, and other non-JSON bodies produce a clear error
// message instead of an opaque "Unexpected end of JSON input"
// SyntaxError. Network failures are reported as a readable error
// rather than an unhandled rejection. On success the parsed JSON
// is returned (or null for an empty body, e.g. a 204).
//
// A 401 on an authenticated request means the session is no
// longer valid, so the stored session is cleared and a
// session-expired event is emitted before the error surfaces.
// Public endpoints such as login and registration opt out,
// because a 401 there is a normal sign-in failure rather than
// an expired session.
async function request(
  path,
  {
    method = "GET",
    headers = {},
    body,
    errorMessage,
    authenticated = true,
  } = {}
) {
  let response

  try {
    response = await fetch(apiUrl(path), {
      method,
      headers,
      ...(body !== undefined ? { body } : {}),
    })
  } catch {
    throw new Error(
      "Unable to reach the server. Check your connection and try again."
    )
  }

  const text = await response.text()

  let data = null

  if (text) {
    try {
      data = JSON.parse(text)
    } catch {
      data = null
    }
  }

  if (!response.ok) {
    if (response.status === 401 && authenticated) {
      notifySessionExpired()
    }

    throw new Error(
      (data && data.detail) ||
        errorMessage ||
        `The request failed (${response.status}). Please try again.`
    )
  }

  return data
}


// Register user
export async function registerUser(
  name,
  email,
  password,
  role = "candidate"
) {
  return request("/auth/register", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      name,
      email,
      password,
      role,
    }),
    errorMessage: "Registration failed",
    authenticated: false,
  })
}


// Login user
export async function loginUser(
  email,
  password
) {
  return request("/auth/login", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      email,
      password,
    }),
    errorMessage: "Login failed",
    authenticated: false,
  })
}


// Get the signed-in user's identity and authoritative role.
// Used to restore and validate the session after a reload.
export async function getCurrentUser() {
  const token = localStorage.getItem("access_token")

  if (!token) {
    throw new Error(
      "You must be logged in to view your account."
    )
  }

  return request("/auth/me", {
    method: "GET",
    headers: {
      Authorization: `Bearer ${token}`,
    },
    errorMessage: "Failed to load your account.",
  })
}


// Upload resume
export async function uploadResume(file) {
  const token = localStorage.getItem(
    "access_token"
  )

  if (!token) {
    throw new Error(
      "You must be logged in to upload a resume."
    )
  }

  const formData = new FormData()

  formData.append("file", file)

  return request("/resumes/upload", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
    },
    body: formData,
    errorMessage: "Resume upload failed",
  })
}


// Get matched jobs
export async function getMatchedJobs(
  resumeId,
  topK = 5
) {
  const token = localStorage.getItem(
    "access_token"
  )

  if (!token) {
    throw new Error(
      "You must be logged in to view job matches."
    )
  }

  return request(`/jobs/match/${resumeId}?top_k=${topK}`, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${token}`,
    },
    errorMessage: "Failed to fetch matched jobs",
  })
}


// Get resume details
export async function getResume(resumeId) {
  const token = localStorage.getItem(
    "access_token"
  )

  if (!token) {
    throw new Error(
      "You must be logged in to view this resume."
    )
  }

  return request(`/resumes/${resumeId}`, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${token}`,
    },
    errorMessage: "Failed to fetch resume details",
  })
}


// Get all resumes belonging to the logged-in user
export async function getMyResumes() {
  const token = localStorage.getItem(
    "access_token"
  )

  if (!token) {
    throw new Error(
      "You must be logged in to view your resumes."
    )
  }

  return request("/resumes/my", {
    method: "GET",
    headers: {
      Authorization: `Bearer ${token}`,
    },
    errorMessage: "Failed to fetch resumes",
  })
}
