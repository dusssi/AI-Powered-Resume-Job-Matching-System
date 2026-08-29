import { BrowserRouter, Routes, Route } from "react-router-dom"

import Navbar from "./components/Navbar"

import Home from "./pages/Home"
import Login from "./pages/Login"
import Register from "./pages/Register"
import UploadResume from "./pages/UploadResume"
import CandidateDashboard from "./pages/CandidateDashboard"


function AppRoutes() {
  return (
    <BrowserRouter>

      <Navbar />

      <Routes>

        <Route
          path="/"
          element={<Home />}
        />

        <Route
          path="/login"
          element={<Login />}
        />

        <Route
          path="/register"
          element={<Register />}
        />

        <Route
          path="/upload-resume"
          element={<UploadResume />}
        />

        <Route
          path="/dashboard"
          element={<CandidateDashboard />}
        />

      </Routes>

    </BrowserRouter>
  )
}


export default AppRoutes