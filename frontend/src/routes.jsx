import { BrowserRouter, Routes, Route, Navigate, useLocation } from "react-router-dom"
import { AuthProvider } from "./context/AuthProvider"
import { useAuth } from "./context/authContext"
import Navbar from "./components/Navbar"
import Home from "./pages/Home"
import Login from "./pages/Login"
import Register from "./pages/Register"
import UploadResume from "./pages/UploadResume"
import ResumeAILab from "./pages/ResumeAILab"
import CareerCopilot from "./pages/CareerCopilot"
import ATSAnalysis from "./pages/ATSAnalysis"
import Applications from "./pages/Applications"
import CandidateDashboard from "./pages/CandidateDashboard"
import CandidateProfile from "./pages/CandidateProfile"
import LearningPage from "./pages/Learning"
import JobDetailPage from "./pages/JobDetail"
import RecruiterDashboard from "./pages/recruiter/RecruiterDashboard"
import RecruiterCandidateDirectory from "./pages/recruiter/RecruiterCandidateDirectory"
import RecruiterJobWorkspace from "./pages/recruiter/RecruiterJobWorkspace"
import RecruiterCandidateDetail from "./pages/recruiter/RecruiterCandidateDetail"
import RecruiterApplications from "./pages/recruiter/RecruiterApplications"

export function ProtectedRoute({ children, roles }) {
  const {isAuthenticated,isReady,user} = useAuth(); const location = useLocation()
  if (!isReady) return <p role="status" className="px-6 py-12 text-center text-sm text-slate-600">Loading session…</p>
  if (!isAuthenticated) return <Navigate to="/login" replace state={{from:location.pathname+location.search}} />
  if (roles && user && !roles.includes(user.role)) return <Navigate to="/" replace />
  return children
}
function AppRoutes() {
  return <BrowserRouter><AuthProvider><Navbar /><Routes>
    <Route path="/" element={<Home />} /><Route path="/login" element={<Login />} /><Route path="/register" element={<Register />} />
    <Route path="/upload-resume" element={<ProtectedRoute roles={["candidate"]}><UploadResume /></ProtectedRoute>} /><Route path="/resume-ai" element={<ProtectedRoute roles={["candidate"]}><ResumeAILab /></ProtectedRoute>} /><Route path="/ats" element={<ProtectedRoute roles={["candidate"]}><ATSAnalysis /></ProtectedRoute>} /><Route path="/copilot" element={<ProtectedRoute roles={["candidate"]}><CareerCopilot /></ProtectedRoute>} /><Route path="/applications" element={<ProtectedRoute roles={["candidate"]}><Applications /></ProtectedRoute>} /><Route path="/dashboard" element={<ProtectedRoute roles={["candidate"]}><CandidateDashboard /></ProtectedRoute>} /><Route path="/profile" element={<ProtectedRoute roles={["candidate"]}><CandidateProfile /></ProtectedRoute>} /><Route path="/learning" element={<ProtectedRoute roles={["candidate"]}><LearningPage /></ProtectedRoute>} /><Route path="/jobs/:externalId" element={<ProtectedRoute roles={["candidate"]}><JobDetailPage /></ProtectedRoute>} />
    <Route path="/recruiter" element={<ProtectedRoute roles={["recruiter"]}><RecruiterDashboard /></ProtectedRoute>} /><Route path="/recruiter/applications" element={<ProtectedRoute roles={["recruiter"]}><RecruiterApplications /></ProtectedRoute>} /><Route path="/recruiter/candidates" element={<ProtectedRoute roles={["recruiter"]}><RecruiterCandidateDirectory /></ProtectedRoute>} /><Route path="/recruiter/jobs/:jobId" element={<ProtectedRoute roles={["recruiter"]}><RecruiterJobWorkspace /></ProtectedRoute>} /><Route path="/recruiter/jobs/:jobId/candidates/:candidateId" element={<ProtectedRoute roles={["recruiter"]}><RecruiterCandidateDetail /></ProtectedRoute>} />
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes></AuthProvider></BrowserRouter>
}
export default AppRoutes
