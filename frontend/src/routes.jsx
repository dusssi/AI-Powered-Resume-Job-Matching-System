import { BrowserRouter, Routes, Route, Navigate, useLocation } from "react-router-dom"

import { AuthProvider } from "./context/AuthProvider"
import { useAuth } from "./context/authContext"
import Navbar from "./components/Navbar"
import Home from "./pages/Home"
import Login from "./pages/Login"
import Register from "./pages/Register"
import UploadResume from "./pages/UploadResume"
import CandidateDashboard from "./pages/CandidateDashboard"
import CandidateProfile from "./pages/CandidateProfile"
import LearningPage from "./pages/Learning"
import JobDetailPage from "./pages/JobDetail"
import RecruiterDashboard from "./pages/recruiter/RecruiterDashboard"
import RecruiterCandidateDirectory from "./pages/recruiter/RecruiterCandidateDirectory"
import RecruiterJobWorkspace from "./pages/recruiter/RecruiterJobWorkspace"
import RecruiterCandidateDetail from "./pages/recruiter/RecruiterCandidateDetail"

// A route is only accessible to a restored, authenticated
// session. The access token alone is not trusted: the auth
// context validates it against /auth/me on load, so an
// expired or otherwise invalid token cannot pass here.
// When `roles` is supplied, the user's authoritative role
// (confirmed by the backend) must be one of them.
export function ProtectedRoute({ children, roles }) {
  const { isAuthenticated, isReady, user } = useAuth()
  const location = useLocation()

  if (!isReady) {
    return (
      <p role="status" className="px-6 py-12 text-center text-sm text-slate-600">
        Loading session…
      </p>
    )
  }

  if (!isAuthenticated) {
    return (
      <Navigate
        to="/login"
        replace
        state={{ from: location.pathname + location.search }}
      />
    )
  }

  if (roles && user && !roles.includes(user.role)) {
    return <Navigate to="/" replace />
  }

  return children
}

function AppRoutes() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Navbar />
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route
            path="/upload-resume"
            element={
              <ProtectedRoute roles={["candidate"]}>
                <UploadResume />
              </ProtectedRoute>
            }
          />
          <Route
            path="/dashboard"
            element={
              <ProtectedRoute roles={["candidate"]}>
                <CandidateDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/profile"
            element={
              <ProtectedRoute roles={["candidate"]}>
                <CandidateProfile />
              </ProtectedRoute>
            }
          />
          <Route
            path="/learning"
            element={
              <ProtectedRoute roles={["candidate"]}>
                <LearningPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/jobs/:externalId"
            element={
              <ProtectedRoute roles={["candidate"]}>
                <JobDetailPage />
              </ProtectedRoute>
            }
          />

          {/* Recruiter workspace. Role checks use the identity confirmed
              by /auth/me, never a client-side claim. */}
          <Route
            path="/recruiter"
            element={
              <ProtectedRoute roles={["recruiter"]}>
                <RecruiterDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/recruiter/candidates"
            element={
              <ProtectedRoute roles={["recruiter"]}>
                <RecruiterCandidateDirectory />
              </ProtectedRoute>
            }
          />
          <Route
            path="/recruiter/jobs/:jobId"
            element={
              <ProtectedRoute roles={["recruiter"]}>
                <RecruiterJobWorkspace />
              </ProtectedRoute>
            }
          />
          <Route
            path="/recruiter/jobs/:jobId/candidates/:candidateId"
            element={
              <ProtectedRoute roles={["recruiter"]}>
                <RecruiterCandidateDetail />
              </ProtectedRoute>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  )
}

export default AppRoutes
