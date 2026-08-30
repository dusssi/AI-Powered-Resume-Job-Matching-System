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
    <div className="min-h-screen bg-gray-50 px-6 py-12">
      <div className="mx-auto max-w-md">

        <div className="rounded-2xl bg-white p-8 shadow-sm">

          <p className="text-sm font-semibold uppercase tracking-wider text-gray-500">
            ResumeMatch AI
          </p>

          <h1 className="mt-2 text-3xl font-bold text-gray-900">
            Create your account
          </h1>

          <p className="mt-2 text-gray-600">
            Register to upload your resume and discover
            AI-powered job matches.
          </p>


          <form
            onSubmit={handleSubmit}
            className="mt-8 space-y-5"
          >

            <div>
              <label className="text-sm font-medium text-gray-700">
                Full Name
              </label>

              <input
                type="text"
                name="name"
                value={form.name}
                onChange={handleChange}
                placeholder="Dushyant Kumar"
                autoComplete="name"
                className="mt-2 w-full rounded-lg border border-gray-300 px-4 py-3 outline-none focus:border-black"
              />
            </div>


            <div>
              <label className="text-sm font-medium text-gray-700">
                Email
              </label>

              <input
                type="email"
                name="email"
                value={form.email}
                onChange={handleChange}
                placeholder="you@example.com"
                autoComplete="email"
                className="mt-2 w-full rounded-lg border border-gray-300 px-4 py-3 outline-none focus:border-black"
              />
            </div>


            <div>
              <label className="text-sm font-medium text-gray-700">
                Password
              </label>

              <input
                type="password"
                name="password"
                value={form.password}
                onChange={handleChange}
                placeholder="At least 6 characters"
                autoComplete="new-password"
                className="mt-2 w-full rounded-lg border border-gray-300 px-4 py-3 outline-none focus:border-black"
              />
            </div>


            <div>
              <label className="text-sm font-medium text-gray-700">
                Confirm Password
              </label>

              <input
                type="password"
                name="confirmPassword"
                value={form.confirmPassword}
                onChange={handleChange}
                placeholder="Re-enter your password"
                autoComplete="new-password"
                className="mt-2 w-full rounded-lg border border-gray-300 px-4 py-3 outline-none focus:border-black"
              />
            </div>


            {error && (
              <div className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
                {error}
              </div>
            )}


            {success && (
              <div className="rounded-lg bg-green-50 p-3 text-sm text-green-700">
                {success}
              </div>
            )}


            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-xl bg-black px-6 py-3 font-semibold text-white transition hover:bg-gray-800 disabled:cursor-not-allowed disabled:opacity-50"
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