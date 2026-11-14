import { useEffect, useState } from "react"
import { Link, useLocation, useNavigate } from "react-router-dom"
import { confirmPasswordReset } from "../services/api"

export default function ResetPassword() {
  const location = useLocation()
  const navigate = useNavigate()
  const [token] = useState(() => {
    // New links use a fragment so the token is not sent in HTTP requests or
    // referrer headers. Keep query parsing for already-issued links.
    const fragmentToken = new URLSearchParams(location.hash.replace(/^#/, "")).get("token")
    return fragmentToken || new URLSearchParams(location.search).get("token") || ""
  })

  useEffect(() => {
    if (location.search || location.hash) {
      navigate({ pathname: location.pathname, search: "", hash: "" }, { replace: true })
    }
  }, [location.pathname, location.search, location.hash, navigate])
  const [password, setPassword] = useState("")
  const [confirmation, setConfirmation] = useState("")
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")

  async function handleSubmit(event) {
    event.preventDefault()
    setError("")
    if (password !== confirmation) {
      setError("The passwords do not match.")
      return
    }
    setLoading(true)
    try {
      await confirmPasswordReset(token, password)
      navigate("/login", { replace: true, state: { passwordReset: true } })
    } catch (err) {
      setError(err.message || "This password reset link could not be used.")
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="min-h-[calc(100vh-64px)] bg-canvas px-5 py-12">
      <section className="mx-auto max-w-md rounded-2xl border border-ink-200 bg-white p-8 shadow-sm">
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-brand-700">Account access</p>
        <h1 className="mt-2 text-2xl font-bold text-ink-950">Choose a new password</h1>
        {!token ? (
          <p role="alert" className="mt-4 rounded-lg bg-rose-50 p-3 text-sm text-rose-800">This reset link is missing its token. Request a new link to continue.</p>
        ) : (
          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <label htmlFor="new-password" className="block text-sm font-medium text-ink-800">New password
              <input id="new-password" type="password" required minLength={8} maxLength={128} autoComplete="new-password" value={password} onChange={(event) => setPassword(event.target.value)} className="mt-2 min-h-11 w-full rounded-lg border border-ink-200 px-3 py-2" />
            </label>
            <label htmlFor="confirm-password" className="block text-sm font-medium text-ink-800">Confirm new password
              <input id="confirm-password" type="password" required minLength={8} maxLength={128} autoComplete="new-password" value={confirmation} onChange={(event) => setConfirmation(event.target.value)} className="mt-2 min-h-11 w-full rounded-lg border border-ink-200 px-3 py-2" />
            </label>
            {error ? <p role="alert" className="rounded-lg bg-rose-50 p-3 text-sm text-rose-800">{error}</p> : null}
            <button type="submit" disabled={loading} className="min-h-11 w-full rounded-lg bg-brand-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{loading ? "Updating password…" : "Update password"}</button>
          </form>
        )}
        <p className="mt-6 text-sm"><Link className="font-semibold text-brand-800 underline" to="/forgot-password">Request another reset link</Link></p>
      </section>
    </main>
  )
}
