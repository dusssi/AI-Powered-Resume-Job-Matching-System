import { useRef, useState } from "react"
import { Link, useLocation, useNavigate } from "react-router-dom"
import { useAuth } from "../context/authContext"
import { loginUser } from "../services/api"
import Button from "../components/ui/Button"
import Field from "../components/ui/Field"
import Input from "../components/ui/Input"
import PasswordInput from "../components/ui/PasswordInput"
import { resolvePostLoginPath } from "../utils/authRouting"

function Login() {
  const navigate = useNavigate()
  const location = useLocation()
  const { login } = useAuth()
  const [form, setForm] = useState({ email: "", password: "" })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")
  // Guards against double submits before the disabled attribute repaints.
  const submitting = useRef(false)

  const handleChange = (event) => {
    const { name, value } = event.target
    setForm((current) => ({ ...current, [name]: value }))
    setError("")
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (submitting.current) return

    const email = form.email.trim()
    if (!email || !form.password) {
      setError("Enter your email and password.")
      return
    }

    submitting.current = true
    setLoading(true)
    setError("")

    try {
      const session = await loginUser({ email, password: form.password })
      const user = session.user
      // The session is stored only after the backend issues a token.
      login(user, session.access_token)
      navigate(
        resolvePostLoginPath({
          requestedPath: location.state?.from,
          role: user?.role,
        }),
        { replace: true }
      )
    } catch (err) {
      setError(err.message || "Login failed.")
    } finally {
      submitting.current = false
      setLoading(false)
    }
  }

  return (
    <main className="min-h-[calc(100vh-73px)] bg-canvas px-4 py-10 sm:px-6 sm:py-16">
      <div className="mx-auto w-full max-w-md">
        <div className="animate-rise rounded-(--radius-panel) border border-ink-200 bg-surface p-6 shadow-raised sm:p-8">
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-brand-700">
            CareerMatch AI
          </p>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-ink-950 sm:text-3xl">
            Welcome back
          </h1>
          <p className="mt-2 text-sm leading-6 text-ink-600">
            Sign in to continue to your AI-powered job matching.
          </p>

          {location.state?.sessionExpired && (
            <p
              role="alert"
              className="mt-6 rounded-(--radius-control) border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900"
            >
              Your session expired. Please sign in again.
            </p>
          )}

          <form onSubmit={handleSubmit} className="mt-7 space-y-5" noValidate>
            <Field label="Email" required>
              <Input
                id="login-email"
                required
                type="email"
                name="email"
                value={form.email}
                onChange={handleChange}
                autoComplete="email"
                placeholder="you@example.com"
                invalid={Boolean(error) && !form.email.trim()}
              />
            </Field>

            <Field label="Password" required>
              <PasswordInput
                id="login-password"
                required
                name="password"
                value={form.password}
                onChange={handleChange}
                autoComplete="current-password"
                invalid={Boolean(error) && !form.password}
              />
            </Field>

            {error && (
              <div
                role="alert"
                className="rounded-(--radius-control) border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
              >
                {error}
              </div>
            )}

            <Button
              type="submit"
              size="lg"
              loading={loading}
              disabled={loading}
              className="w-full"
            >
              {loading ? "Signing in…" : "Sign in"}
            </Button>
          </form>

          <p className="mt-6 text-center text-sm text-ink-600">
            Don’t have an account?{" "}
            <Link
              to="/register"
              className="font-semibold text-brand-700 underline decoration-brand-300 underline-offset-2 transition-colors hover:text-brand-800"
            >
              Create account
            </Link>
          </p>
        </div>
      </div>
    </main>
  )
}

export default Login
