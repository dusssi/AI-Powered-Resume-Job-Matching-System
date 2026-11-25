import { request } from "./learningProgressService"

export const discoverCourses = body => request("/learning/catalog", { method: "POST", body })
export const learningResumes = () => request("/resumes/my")
export const savePath = key => request(`/learning/paths/${encodeURIComponent(key)}/save`, { method: "POST" })
export const saveCourse = course => request("/learning/items", {
  method: "POST", body: { skill: course.skills[0], resource_key: course.key },
})
