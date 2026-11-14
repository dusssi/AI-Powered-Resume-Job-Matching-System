import { BrowserRouter, Routes, Route, Navigate, useLocation } from "react-router-dom"
import { AuthProvider } from "./context/AuthProvider"
import { useAuth } from "./context/authContext"
import Navbar from "./components/Navbar"
import AppShell from "./components/layout/AppShell"
import Home from "./pages/Home"
import Login from "./pages/Login"
import Register from "./pages/Register"
import ForgotPassword from "./pages/ForgotPassword"
import ResetPassword from "./pages/ResetPassword"
import UploadResume from "./pages/UploadResume"
import CandidateDashboard from "./pages/CandidateDashboard"
import CandidateProfile from "./pages/CandidateProfile"
import LearningPage from "./pages/Learning"
import JobDetailPage from "./pages/JobDetail"
import RecruiterDashboard from "./pages/recruiter/RecruiterDashboard"
import RecruiterCandidateDirectory from "./pages/recruiter/RecruiterCandidateDirectory"
import RecruiterJobWorkspace from "./pages/recruiter/RecruiterJobWorkspace"
import RecruiterCandidateDetail from "./pages/recruiter/RecruiterCandidateDetail"
import RecruiterAnalytics from "./pages/recruiter/RecruiterAnalytics"
import GreenhouseIntegration from "./pages/recruiter/GreenhouseIntegration"
import CareerCopilot from "./pages/CareerCopilot"
import ResumeAILab from "./pages/ResumeAILab"
import ApplicationsPage from "./pages/ApplicationsPage"
import OpenJobs from "./pages/OpenJobs"
import SkillGapPage from "./pages/SkillGapPage"
import ResumeEvidenceReview from "./pages/ResumeEvidenceReview"

export function ProtectedRoute({ children, roles }) {
  const {isAuthenticated,isReady,user} = useAuth(); const location = useLocation()
  if (!isReady) return <p role="status" className="px-6 py-12 text-center text-sm text-slate-600">Loading session…</p>
  if (!isAuthenticated) return <Navigate to="/login" replace state={{from:location.pathname+location.search}} />
  if (roles && user && !roles.includes(user.role)) return <Navigate to="/" replace />
  return children
}
function AppRoutes() {
  return <BrowserRouter><AuthProvider><Navbar /><AppShell><Routes>
    <Route path="/" element={<Home />} /><Route path="/login" element={<Login />} /><Route path="/register" element={<Register />} /><Route path="/forgot-password" element={<ForgotPassword />} /><Route path="/reset-password" element={<ResetPassword />} />
    <Route path="/upload-resume" element={<ProtectedRoute roles={["candidate"]}><UploadResume /></ProtectedRoute>} /><Route path="/dashboard" element={<ProtectedRoute roles={["candidate"]}><CandidateDashboard /></ProtectedRoute>} /><Route path="/profile" element={<ProtectedRoute roles={["candidate"]}><CandidateProfile /></ProtectedRoute>} /><Route path="/copilot" element={<ProtectedRoute roles={["candidate"]}><CareerCopilot /></ProtectedRoute>} /><Route path="/learning" element={<ProtectedRoute roles={["candidate"]}><LearningPage /></ProtectedRoute>} /><Route path="/jobs/:externalId" element={<ProtectedRoute roles={["candidate"]}><JobDetailPage /></ProtectedRoute>} />
    <Route path="/resume-lab" element={<ProtectedRoute roles={["candidate"]}><ResumeAILab /></ProtectedRoute>} /><Route path="/applications" element={<ProtectedRoute roles={["candidate"]}><ApplicationsPage /></ProtectedRoute>} /><Route path="/openings" element={<ProtectedRoute roles={["candidate"]}><OpenJobs /></ProtectedRoute>} />
    <Route path="/resume-ai" element={<ProtectedRoute roles={["candidate"]}><ResumeAILab /></ProtectedRoute>} /><Route path="/skill-gap" element={<ProtectedRoute roles={["candidate"]}><SkillGapPage /></ProtectedRoute>} />
    <Route path="/resume-evidence/:resumeId" element={<ProtectedRoute roles={["candidate"]}><ResumeEvidenceReview /></ProtectedRoute>} />
    <Route path="/recruiter" element={<ProtectedRoute roles={["recruiter"]}><RecruiterDashboard /></ProtectedRoute>} /><Route path="/recruiter/analytics" element={<ProtectedRoute roles={["recruiter"]}><RecruiterAnalytics /></ProtectedRoute>} /><Route path="/recruiter/integrations" element={<ProtectedRoute roles={["recruiter"]}><GreenhouseIntegration /></ProtectedRoute>} /><Route path="/recruiter/candidates" element={<ProtectedRoute roles={["recruiter"]}><RecruiterCandidateDirectory /></ProtectedRoute>} /><Route path="/recruiter/jobs/:jobId" element={<ProtectedRoute roles={["recruiter"]}><RecruiterJobWorkspace /></ProtectedRoute>} /><Route path="/recruiter/jobs/:jobId/candidates/:candidateId" element={<ProtectedRoute roles={["recruiter"]}><RecruiterCandidateDetail /></ProtectedRoute>} />
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes></AppShell></AuthProvider></BrowserRouter>
}
export default AppRoutes
