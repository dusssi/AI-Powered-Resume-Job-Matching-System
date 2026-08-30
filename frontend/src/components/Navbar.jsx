import { Link, useLocation, useNavigate } from "react-router-dom"


function Navbar() {
  const location = useLocation()
  const navigate = useNavigate()

  const isLoggedIn = Boolean(
    localStorage.getItem("access_token")
  )

  const isActive = (path) => {
    return location.pathname === path
  }


  const handleLogout = () => {
    localStorage.removeItem("access_token")
    localStorage.removeItem("user")

    navigate("/login")
  }


  return (
    <nav className="border-b border-gray-200 bg-white">

      <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">

        {/* Logo */}
        <Link
          to="/"
          className="text-xl font-bold tracking-tight text-gray-950"
        >
          ResumeMatch AI
        </Link>


        {/* Navigation */}
        <div className="flex items-center gap-2 text-sm">

          {/* Home */}
          <Link
            to="/"
            className={`rounded-lg px-4 py-2 font-medium transition ${
              isActive("/")
                ? "bg-gray-100 text-gray-950"
                : "text-gray-600 hover:bg-gray-50 hover:text-gray-950"
            }`}
          >
            Home
          </Link>


          {isLoggedIn ? (
            <>
              {/* Upload Resume */}
              <Link
                to="/upload-resume"
                className={`rounded-lg px-4 py-2 font-medium transition ${
                  isActive("/upload-resume")
                    ? "bg-gray-100 text-gray-950"
                    : "text-gray-600 hover:bg-gray-50 hover:text-gray-950"
                }`}
              >
                Upload Resume
              </Link>


              {/* Dashboard */}
              <Link
                to="/dashboard"
                className={`rounded-lg px-4 py-2 font-medium transition ${
                  isActive("/dashboard")
                    ? "bg-gray-100 text-gray-950"
                    : "text-gray-600 hover:bg-gray-50 hover:text-gray-950"
                }`}
              >
                Dashboard
              </Link>


              {/* Logout */}
              <button
                type="button"
                onClick={handleLogout}
                className="ml-2 rounded-lg bg-gray-950 px-4 py-2 font-semibold text-white transition hover:bg-gray-800"
              >
                Logout
              </button>
            </>
          ) : (
            <>
              {/* Login */}
              <Link
                to="/login"
                className={`ml-2 rounded-lg px-4 py-2 font-medium transition ${
                  isActive("/login")
                    ? "bg-gray-100 text-gray-950"
                    : "text-gray-600 hover:bg-gray-50 hover:text-gray-950"
                }`}
              >
                Login
              </Link>


              {/* Register */}
              <Link
                to="/register"
                className="rounded-lg bg-gray-950 px-4 py-2 font-semibold text-white transition hover:bg-gray-800"
              >
                Register
              </Link>
            </>
          )}

        </div>

      </div>

    </nav>
  )
}


export default Navbar