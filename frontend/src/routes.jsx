import { BrowserRouter, Routes, Route, Navigate, useLocation } from "react-router-dom"
import { lazy, Suspense } from "react"
import { AuthProvider } from "./context/AuthProvider"
import { MotionProvider } from "./context/MotionProvider"
import { useAuth } from "./context/authContext"
import Navbar from "./components/Navbar"
import WorkspaceJourney from "./components/WorkspaceJourney"
import Spinner from "./components/ui/Spinner"
import Home from "./pages/Home"
import Login from "./pages/Login"
import Register from "./pages/Register"
import { homeForRole } from "./utils/authRouting"

const Settings = lazy(() => import("./pages/Settings"))
const UploadResume = lazy(() => import("./pages/UploadResume"))
const ResumeAILab = lazy(() => import("./pages/ResumeAILab"))
const CareerCopilot = lazy(() => import("./pages/CareerCopilot"))
const ATSAnalysis = lazy(() => import("./pages/ATSAnalysis"))
const Applications = lazy(() => import("./pages/Applications"))
const CandidateDashboard = lazy(() => import("./pages/CandidateDashboard"))
const CandidateProfile = lazy(() => import("./pages/CandidateProfile"))
const LearningPage = lazy(() => import("./pages/Learning"))
const JobDetailPage = lazy(() => import("./pages/JobDetail"))
const RecruiterDashboard = lazy(() => import("./pages/recruiter/RecruiterDashboard"))
const RecruiterCandidateDirectory = lazy(() => import("./pages/recruiter/RecruiterCandidateDirectory"))
const RecruiterJobWorkspace = lazy(() => import("./pages/recruiter/RecruiterJobWorkspace"))
const RecruiterCandidateDetail = lazy(() => import("./pages/recruiter/RecruiterCandidateDetail"))
const RecruiterApplications = lazy(() => import("./pages/recruiter/RecruiterApplications"))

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
          <WorkspaceJourney />
          <Suspense fallback={<div className="p-10"><Spinner label="Loading workspace" /></div>}>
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
          </Suspense>
        </AuthProvider>
      </MotionProvider>
    </BrowserRouter>
  )
}

export default AppRoutes
