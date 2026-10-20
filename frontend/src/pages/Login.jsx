import { useState } from "react"
import { useLocation, useNavigate } from "react-router-dom"
import { useAuth } from "../context/authContext"
import { loginUser } from "../services/api"


function Login() {
  const navigate = useNavigate()
  const location = useLocation()
  const { login } = useAuth()

  const [form, setForm] = useState({
    email: "",
    password: "",
  })

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")

  const handleChange = (event) => {
    setForm({
      ...form,
      [event.target.name]: event.target.value,
    })

    setError("")
  }

  const handleSubmit = async (event) => {
    event.preventDefault()

    if (!form.email.trim()) {
      setError("Please enter your email.")
      return
    }

    if (!form.password) {
      setError("Please enter your password.")
      return
    }

    try {
      setLoading(true)
      setError("")

      const data = await loginUser(
        form.email,
        form.password,
      )

      // The backend returns the identity (including the
      // authoritative role) nested under `user`. Storing it
      // through the auth context keeps the token and the
      // signed-in user in sync.
      login(data.user, data.access_token)

      // Return to the page the user was sent away from only when that
      // page belongs to their authoritative role. Otherwise land on the
      // role's own home instead of bouncing off a role-guarded route.
      const requested = location.state?.from
      const isRecruiter = data.user?.role === "recruiter"
      const canReturn = typeof requested === "string" && (
        isRecruiter
          ? requested.startsWith("/recruiter")
          : !requested.startsWith("/recruiter")
      )

      navigate(
        canReturn ? requested : isRecruiter ? "/recruiter" : "/upload-resume",
        { replace: Boolean(location.state?.sessionExpired) },
      )
    } catch (err) {
      console.error(err)
      setError(err.message || "Login failed.")
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-[calc(100vh-64px)] bg-canvas px-5 py-10 sm:px-6 sm:py-16">
      <div className="mx-auto max-w-md">

        <div className="rounded-2xl border border-ink-200 bg-white p-6 shadow-sm sm:p-8">

          <p className="text-sm font-semibold uppercase tracking-wider text-gray-500">
            CareerMatch AI
          </p>

          <h1 className="mt-2 text-3xl font-bold text-gray-900">
            Welcome back
          </h1>

          <p className="mt-2 text-gray-600">
            Login to continue to your AI-powered job matching.
          </p>

          {location.state?.sessionExpired && (
            <p role="alert" className="mt-6 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
              Your session expired. Please sign in again to continue.
            </p>
          )}
          {!location.state?.sessionExpired && location.state?.from && (
            <p role="status" className="mt-6 rounded-lg bg-slate-50 p-3 text-sm text-slate-700">
              Sign in to continue where you left off.
            </p>
          )}

          <form
            onSubmit={handleSubmit}
            className="mt-8 space-y-5"
          >

            <div>
              <label htmlFor="login-email" className="text-sm font-medium text-gray-700">
                Email
              </label>

              <input
                id="login-email"
                type="email"
                name="email"
                value={form.email}
                onChange={handleChange}
                placeholder="you@example.com"
                autoComplete="email"
                className="mt-2 min-h-11 w-full rounded-lg border border-ink-200 bg-white px-3 py-2.5 text-ink-950 placeholder:text-ink-400 focus:border-brand-600"
              />
            </div>

            <div>
              <label htmlFor="login-password" className="text-sm font-medium text-gray-700">
                Password
              </label>

              <input
                id="login-password"
                type="password"
                name="password"
                value={form.password}
                onChange={handleChange}
                placeholder="Your password"
                autoComplete="current-password"
                className="mt-2 min-h-11 w-full rounded-lg border border-ink-200 bg-white px-3 py-2.5 text-ink-950 placeholder:text-ink-400 focus:border-brand-600"
              />
            </div>

            {error && (
              <div role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="min-h-11 w-full rounded-lg bg-brand-600 px-5 py-3 font-semibold text-white transition hover:bg-brand-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {loading ? "Logging in..." : "Login"}
            </button>

          </form>

          <p className="mt-6 text-center text-sm text-gray-600">
            Don't have an account?{" "}
            <button
              type="button"
              onClick={() => navigate("/register")}
              className="font-semibold text-black hover:underline"
            >
              Create account
            </button>
          </p>

        </div>

      </div>
    </div>
  )
}

export default Login