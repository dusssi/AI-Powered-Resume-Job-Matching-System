const API_BASE = "http://127.0.0.1:8000"


// Register user
export async function registerUser(
  name,
  email,
  password
) {
  const response = await fetch(
    `${API_BASE}/auth/register`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        name,
        email,
        password,
      }),
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      data.detail || "Registration failed"
    )
  }

  return data
}


// Login user
export async function loginUser(
  email,
  password
) {
  const response = await fetch(
    `${API_BASE}/auth/login`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        email,
        password,
      }),
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      data.detail || "Login failed"
    )
  }

  return data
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

  const response = await fetch(
    `${API_BASE}/resumes/upload`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
      },
      body: formData,
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      data.detail || "Resume upload failed"
    )
  }

  return data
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

  const response = await fetch(
    `${API_BASE}/jobs/match/${resumeId}?top_k=${topK}`,
    {
      method: "GET",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      data.detail || "Failed to fetch matched jobs"
    )
  }

  return data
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

  const response = await fetch(
    `${API_BASE}/resumes/${resumeId}`,
    {
      method: "GET",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      data.detail || "Failed to fetch resume details"
    )
  }

  return data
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

  const response = await fetch(
    `${API_BASE}/resumes/my`,
    {
      method: "GET",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      data.detail || "Failed to fetch resumes"
    )
  }

  return data
}