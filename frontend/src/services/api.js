const API_BASE = "http://127.0.0.1:8000";


// Upload resume
export async function uploadResume(file) {
  const formData = new FormData();

  formData.append("file", file);

  const response = await fetch(
    `${API_BASE}/resumes/upload`,
    {
      method: "POST",
      body: formData,
    }
  );

  if (!response.ok) {
    throw new Error("Resume upload failed");
  }

  return response.json();
}


// Get matched jobs
export async function getMatchedJobs(
  resumeId,
  topK = 5
) {
  const response = await fetch(
    `${API_BASE}/jobs/match/${resumeId}?top_k=${topK}`
  );

  if (!response.ok) {
    throw new Error("Failed to fetch matched jobs");
  }

  return response.json();
}


// Get resume details
export async function getResume(resumeId) {
  const response = await fetch(
    `${API_BASE}/resumes/${resumeId}`
  );

  if (!response.ok) {
    throw new Error("Failed to fetch resume details");
  }

  return response.json();
}