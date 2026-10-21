import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { registerUser } from "../services/api"


function Register() {
  const navigate = useNavigate()

  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    confirmPassword: "",
    role: "candidate",
  })

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")
  const [success, setSuccess] = useState("")


  const handleChange = (event) => {
    setForm({
      ...form,
      [event.target.name]: event.target.value,
    })

    setError("")
    setSuccess("")
  }


  const handleSubmit = async (event) => {
    event.preventDefault()

    setError("")
    setSuccess("")


    if (!form.name.trim()) {
      setError("Please enter your name.")
      return
    }


    if (!form.email.trim()) {
      setError("Please enter your email.")
      return
    }


    if (!form.password) {
      setError("Please enter a password.")
      return
    }


    if (form.password.length < 6) {
      setError(
        "Password must contain at least 6 characters."
      )
      return
    }


    if (form.password !== form.confirmPassword) {
      setError("Passwords do not match.")
      return
    }


    try {
      setLoading(true)

      const data = await registerUser(
        form.name,
        form.email,
        form.password,
        form.role,
      )

      console.log("Registration successful:", data)

      setSuccess(
        "Account created successfully. Redirecting to login..."
      )

      setTimeout(() => {
        navigate("/login")
      }, 1000)

    } catch (err) {
      console.error(err)
      setError(
        err.message || "Registration failed."
      )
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
            Create your account
          </h1>

          <p className="mt-2 text-gray-600">
            Choose how you want to use CareerMatch AI.
          </p>


          <form
            onSubmit={handleSubmit}
            className="mt-8 space-y-5"
          >

            <div>
              <label htmlFor="register-name" className="text-sm font-medium text-gray-700">
                Full Name
              </label>

              <input
                id="register-name"
                type="text"
                name="name"
                value={form.name}
                onChange={handleChange}
                placeholder="Dushyant Kumar"
                autoComplete="name"
                className="mt-2 min-h-11 w-full rounded-lg border border-ink-200 bg-white px-3 py-2.5 text-ink-950 placeholder:text-ink-400 focus:border-brand-600"
              />
            </div>


            <div>
              <label htmlFor="register-email" className="text-sm font-medium text-gray-700">
                Email
              </label>

              <input
                id="register-email"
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
              <label htmlFor="register-role" className="text-sm font-medium text-gray-700">
                I want to join as
              </label>
              <select
                id="register-role"
                name="role"
                value={form.role}
                onChange={handleChange}
                className="mt-2 min-h-11 w-full rounded-lg border border-ink-200 bg-white px-3 py-2.5 text-ink-950 focus:border-brand-600"
              >
                <option value="candidate">Candidate — find jobs and improve my resume</option>
                <option value="recruiter">Recruiter — post roles and discover candidates</option>
              </select>
              <p className="mt-2 text-xs leading-5 text-gray-500">
                Choose the account type that matches your needs. Recruiter accounts can access candidate information and hiring tools.
              </p>
            </div>


            <div>
              <label htmlFor="register-password" className="text-sm font-medium text-gray-700">
                Password
              </label>

              <input
                id="register-password"
                type="password"
                name="password"
                value={form.password}
                onChange={handleChange}
                placeholder="At least 6 characters"
                autoComplete="new-password"
                className="mt-2 min-h-11 w-full rounded-lg border border-ink-200 bg-white px-3 py-2.5 text-ink-950 placeholder:text-ink-400 focus:border-brand-600"
              />
            </div>


            <div>
              <label htmlFor="register-confirm-password" className="text-sm font-medium text-gray-700">
                Confirm Password
              </label>

              <input
                id="register-confirm-password"
                type="password"
                name="confirmPassword"
                value={form.confirmPassword}
                onChange={handleChange}
                placeholder="Re-enter your password"
                autoComplete="new-password"
                className="mt-2 min-h-11 w-full rounded-lg border border-ink-200 bg-white px-3 py-2.5 text-ink-950 placeholder:text-ink-400 focus:border-brand-600"
              />
            </div>


            {error && (
              <div role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
                {error}
              </div>
            )}


            {success && (
              <div role="status" className="rounded-lg bg-green-50 p-3 text-sm text-green-700">
                {success}
              </div>
            )}


            <button
              type="submit"
              disabled={loading}
              className="min-h-11 w-full rounded-lg bg-brand-600 px-5 py-3 font-semibold text-white transition hover:bg-brand-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {loading
                ? "Creating account..."
                : "Create Account"}
            </button>

          </form>


          <p className="mt-6 text-center text-sm text-gray-600">
            Already have an account?{" "}

            <button
              type="button"
              onClick={() => navigate("/login")}
              className="font-semibold text-black hover:underline"
            >
              Login
            </button>
          </p>

        </div>

      </div>
    </div>
  )
}


export default Register
