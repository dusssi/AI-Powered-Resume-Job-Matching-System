import { useEffect, useRef, useState } from "react"
import { Link, useNavigate, useSearchParams } from "react-router-dom"
import { registerUser } from "../services/api"
import Button from "../components/ui/Button"
import Field from "../components/ui/Field"
import Input from "../components/ui/Input"
import PasswordInput from "../components/ui/PasswordInput"
import Select from "../components/ui/Select"

const PASSWORD_MIN_LENGTH = 8
const REDIRECT_DELAY_MS = 2600

/**
 * Registration creates the account only. POST /auth/register returns
 * {message, user} without a token, so this screen confirms the account and
 * hands the user to sign-in — it never fabricates a session.
 */
function Register() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    confirmPassword: "",
    recruiterInvitation: "",
    role: searchParams.get("role") === "recruiter" ? "recruiter" : "candidate",
  })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")
  const [createdEmail, setCreatedEmail] = useState("")
  const submitting = useRef(false)
  const redirectTimer = useRef(null)

  useEffect(() => () => {
    if (redirectTimer.current) window.clearTimeout(redirectTimer.current)
  }, [])

  const handleChange = (event) => {
    const { name, value } = event.target
    setForm((current) => ({ ...current, [name]: value }))
    setError("")
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (submitting.current) return

    const name = form.name.trim()
    const email = form.email.trim()

    if (!name || !email) {
      setError("Please enter your name and email.")
      return
    }
    if (form.password.length < PASSWORD_MIN_LENGTH) {
      // The field already shows (and announced) this exact rule, so only
      // surface a form-level message when it is not on screen yet.
      setError(
        passwordTooShort
          ? ""
          : `Password must contain at least ${PASSWORD_MIN_LENGTH} characters.`,
      )
      return
    }
    if (form.password !== form.confirmPassword) {
      setError(passwordsDiffer ? "" : "Passwords do not match.")
      return
    }
    if (form.role === "recruiter" && !form.recruiterInvitation.trim()) {
      setError("Enter the invitation issued for your email address.")
      return
    }

    submitting.current = true
    setLoading(true)
    setError("")

    try {
      await registerUser({ name, email, password: form.password, role: form.role,
        ...(form.role === "recruiter" ? { recruiterInvitation: form.recruiterInvitation } : {}) })
      setCreatedEmail(email)
      redirectTimer.current = window.setTimeout(() => {
        navigate(`/login?registered=1&email=${encodeURIComponent(email)}`, { replace: true })
      }, REDIRECT_DELAY_MS)
    } catch (err) {
      setError(err.message || "Registration failed.")
    } finally {
      submitting.current = false
      setLoading(false)
    }
  }

  const passwordTooShort = form.password.length > 0 && form.password.length < PASSWORD_MIN_LENGTH
  const passwordsDiffer = form.confirmPassword.length > 0 && form.password !== form.confirmPassword

  if (createdEmail) {
    return (
      <main className="min-h-[calc(100vh-73px)] bg-canvas px-4 py-10 sm:px-6 sm:py-16">
        <div className="mx-auto w-full max-w-md">
          <div className="animate-rise rounded-(--radius-panel) border border-ink-200 bg-surface p-6 shadow-raised sm:p-8">
            <div
              aria-hidden="true"
              className="flex h-11 w-11 items-center justify-center rounded-full bg-brand-50 text-brand-700"
            >
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className="h-5 w-5">
                <path d="m4 12.5 5 5L20 6.5" />
              </svg>
            </div>
            <h1 className="mt-4 text-2xl font-semibold tracking-tight text-ink-950">
              Account created
            </h1>
            <p role="status" className="mt-2 text-sm leading-6 text-ink-600">
              Account created. Your {form.role} account for{" "}
              <span className="font-medium text-ink-900">{createdEmail}</span> is ready. Sign in
              to continue — no session is created until you sign in.
            </p>
            <Button
              size="lg"
              className="mt-6 w-full"
              onClick={() => navigate(`/login?registered=1&email=${encodeURIComponent(createdEmail)}`, { replace: true })}
            >
              Continue to sign in
            </Button>
            <p className="mt-3 text-center text-xs text-ink-500">
              Taking you to sign in automatically…
            </p>
          </div>
        </div>
      </main>
    )
  }

  return (
    <main className="min-h-[calc(100vh-73px)] bg-canvas px-4 py-10 sm:px-6 sm:py-16">
      <div className="mx-auto w-full max-w-md">
        <div className="animate-rise rounded-(--radius-panel) border border-ink-200 bg-surface p-6 shadow-raised sm:p-8">
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-brand-700">
            CareerMatch AI
          </p>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-ink-950 sm:text-3xl">
            Create your account
          </h1>
          <p className="mt-2 text-sm leading-6 text-ink-600">
            Register as a candidate or recruiter.
          </p>

          <form onSubmit={handleSubmit} className="mt-7 space-y-5" noValidate>
            <Field label="Full name" required>
              <Input
                required
                name="name"
                value={form.name}
                onChange={handleChange}
                autoComplete="name"
                placeholder="Priya Raman"
              />
            </Field>

            <Field label="Email" required>
              <Input
                required
                type="email"
                name="email"
                value={form.email}
                onChange={handleChange}
                autoComplete="email"
                placeholder="you@example.com"
              />
            </Field>

            <Field label="Account type" hint="Candidates get job matching; recruiters get hiring tools.">
              <Select name="role" value={form.role} onChange={handleChange}>
                <option value="candidate">Candidate</option>
                <option value="recruiter">Recruiter</option>
              </Select>
            </Field>

            {form.role === "recruiter" && (
              <Field label="Recruiter invitation" required hint="Request an invitation from the application administrator for your email address.">
                <Input name="recruiterInvitation" value={form.recruiterInvitation}
                  onChange={handleChange} autoComplete="off" required />
              </Field>
            )}

            <Field
              label="Password"
              required
              hint={`At least ${PASSWORD_MIN_LENGTH} characters.`}
              error={passwordTooShort ? `Password must contain at least ${PASSWORD_MIN_LENGTH} characters.` : undefined}
            >
              <PasswordInput
                required
                minLength={PASSWORD_MIN_LENGTH}
                name="password"
                value={form.password}
                onChange={handleChange}
                autoComplete="new-password"
                invalid={passwordTooShort}
              />
            </Field>

            <Field
              label="Confirm password"
              required
              error={passwordsDiffer ? "Passwords do not match." : undefined}
            >
              <PasswordInput
                required
                name="confirmPassword"
                value={form.confirmPassword}
                onChange={handleChange}
                autoComplete="new-password"
                invalid={passwordsDiffer}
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
              {loading ? "Creating account…" : "Create account"}
            </Button>
          </form>

          <p className="mt-6 text-center text-sm text-ink-600">
            Already have an account?{" "}
            <Link
              to="/login"
              className="font-semibold text-brand-700 underline decoration-brand-300 underline-offset-2 transition-colors hover:text-brand-800"
            >
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </main>
  )
}

export default Register
