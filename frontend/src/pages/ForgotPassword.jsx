import { useState } from "react"
import { Link } from "react-router-dom"
import { requestPasswordReset } from "../services/api"

export default function ForgotPassword() {
  const [email, setEmail] = useState("")
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")
  const [submitted, setSubmitted] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setLoading(true)
    setError("")
    try {
      await requestPasswordReset(email.trim())
      setSubmitted(true)
    } catch (err) {
      setError(err.message || "Password reset could not be requested.")
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="min-h-[calc(100vh-64px)] bg-canvas px-5 py-12">
      <section className="mx-auto max-w-md rounded-2xl border border-ink-200 bg-white p-8 shadow-sm">
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-brand-700">Account access</p>
        <h1 className="mt-2 text-2xl font-bold text-ink-950">Reset your password</h1>
        {submitted ? (
          <p role="status" className="mt-4 rounded-lg bg-brand-50 p-4 text-sm leading-6 text-brand-900">
            If an account exists for that email, a password reset link will be sent. Check your inbox and spam folder.
          </p>
        ) : (
          <>
            <p className="mt-3 text-sm leading-6 text-ink-600">Enter the email address associated with your account. For privacy, the same confirmation is shown whether or not an account exists.</p>
            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
              <label htmlFor="reset-email" className="block text-sm font-medium text-ink-800">
                Email address
                <input id="reset-email" type="email" required autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} className="mt-2 min-h-11 w-full rounded-lg border border-ink-200 px-3 py-2" />
              </label>
              {error ? <p role="alert" className="rounded-lg bg-rose-50 p-3 text-sm text-rose-800">{error}</p> : null}
              <button type="submit" disabled={loading} className="min-h-11 w-full rounded-lg bg-brand-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{loading ? "Sending request…" : "Send reset link"}</button>
            </form>
          </>
        )}
        <p className="mt-6 text-sm"><Link className="font-semibold text-brand-800 underline" to="/login">Back to sign in</Link></p>
      </section>
    </main>
  )
}
