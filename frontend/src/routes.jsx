import { BrowserRouter, Routes, Route, Navigate, useLocation } from "react-router-dom"
import { AuthProvider } from "./context/AuthProvider"
import { MotionProvider } from "./context/MotionProvider"
import { useAuth } from "./context/authContext"
import Navbar from "./components/Navbar"
import Spinner from "./components/ui/Spinner"
import Home from "./pages/Home"
import Login from "./pages/Login"
import Register from "./pages/Register"
import Settings from "./pages/Settings"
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
import { homeForRole } from "./utils/authRouting"

/** Shown while a stored session is being validated against the backend. */
function SessionLoading() {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center gap-3 px-6 py-12 text-sm font-medium text-ink-600">
      {/* Spinner owns the single status region so the state is announced once. */}
      <Spinner label="Loading session" />
      <span aria-hidden="true">Loading session…</span>
    </div>
  )
}

export function ProtectedRoute({ children, roles }) {
  const { isAuthenticated, isReady, user } = useAuth()
  const location = useLocation()
  if (!isReady) return <SessionLoading />
  if (!isAuthenticated) {
    return (
      <Navigate
        to="/login"
        replace
        state={{ from: location.pathname + location.search }}
      />
    )
  }
  // Role checks here are UX only; every request is still authorised by the API.
  if (roles && user && !roles.includes(user.role)) {
    return <Navigate to="/" replace />
  }
  return children
}

/**
 * Keeps signed-in users away from the auth screens. The backend role is
 * authoritative, so the destination is always the role's own home.
 */
export function GuestRoute({ children }) {
  const { isAuthenticated, isReady, user } = useAuth()
  if (!isReady) return <SessionLoading />
  if (isAuthenticated) return <Navigate to={homeForRole(user?.role)} replace />
  return children
}

function AppRoutes() {
  return (
    <BrowserRouter>
      <MotionProvider>
        <AuthProvider>
          <Navbar />
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/login" element={<GuestRoute><Login /></GuestRoute>} />
            <Route path="/register" element={<GuestRoute><Register /></GuestRoute>} />

            <Route path="/settings" element={<ProtectedRoute><Settings /></ProtectedRoute>} />

            <Route path="/upload-resume" element={<ProtectedRoute roles={["candidate"]}><UploadResume /></ProtectedRoute>} />
            <Route path="/resume-ai" element={<ProtectedRoute roles={["candidate"]}><ResumeAILab /></ProtectedRoute>} />
            <Route path="/ats" element={<ProtectedRoute roles={["candidate"]}><ATSAnalysis /></ProtectedRoute>} />
            <Route path="/copilot" element={<ProtectedRoute roles={["candidate"]}><CareerCopilot /></ProtectedRoute>} />
            <Route path="/applications" element={<ProtectedRoute roles={["candidate"]}><Applications /></ProtectedRoute>} />
            <Route path="/dashboard" element={<ProtectedRoute roles={["candidate"]}><CandidateDashboard /></ProtectedRoute>} />
            <Route path="/profile" element={<ProtectedRoute roles={["candidate"]}><CandidateProfile /></ProtectedRoute>} />
            <Route path="/learning" element={<ProtectedRoute roles={["candidate"]}><LearningPage /></ProtectedRoute>} />
            <Route path="/jobs/:externalId" element={<ProtectedRoute roles={["candidate"]}><JobDetailPage /></ProtectedRoute>} />

            <Route path="/recruiter" element={<ProtectedRoute roles={["recruiter"]}><RecruiterDashboard /></ProtectedRoute>} />
            <Route path="/recruiter/applications" element={<ProtectedRoute roles={["recruiter"]}><RecruiterApplications /></ProtectedRoute>} />
            <Route path="/recruiter/candidates" element={<ProtectedRoute roles={["recruiter"]}><RecruiterCandidateDirectory /></ProtectedRoute>} />
            <Route path="/recruiter/jobs/:jobId" element={<ProtectedRoute roles={["recruiter"]}><RecruiterJobWorkspace /></ProtectedRoute>} />
            <Route path="/recruiter/jobs/:jobId/candidates/:candidateId" element={<ProtectedRoute roles={["recruiter"]}><RecruiterCandidateDetail /></ProtectedRoute>} />

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </AuthProvider>
      </MotionProvider>
    </BrowserRouter>
  )
}

export default AppRoutes
