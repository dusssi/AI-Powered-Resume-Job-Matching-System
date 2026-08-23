import { Link } from "react-router-dom"

function Navbar() {
  return (
    <nav className="border-b bg-white">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
        <Link to="/" className="text-xl font-bold text-gray-900">
          ResumeMatch AI
        </Link>

        <div className="flex items-center gap-6 text-sm">
          <Link to="/" className="text-gray-700 hover:text-black">
            Home
          </Link>

          <Link to="/login" className="text-gray-700 hover:text-black">
            Login
          </Link>

          <Link
            to="/register"
            className="rounded-lg bg-black px-4 py-2 text-white hover:bg-gray-800"
          >
            Register
          </Link>
        </div>
      </div>
    </nav>
  )
}

export default Navbar