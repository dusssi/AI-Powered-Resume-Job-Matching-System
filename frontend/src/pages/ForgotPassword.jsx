import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { requireSupabase } from "../services/supabase"

export default function ForgotPassword() {
  const [email, setEmail] = useState("")
  const [message, setMessage] = useState("")
  const [error, setError] = useState("")
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()

  async function submit(event) {
    event.preventDefault()
    setLoading(true); setError(""); setMessage("")
    try {
      const { error: requestError } = await requireSupabase().auth.resetPasswordForEmail(email.trim(), {
        redirectTo: `${window.location.origin}/reset-password`,
      })
      if (requestError) throw requestError
      setMessage("If an account exists for this email, a password-reset link has been sent.")
    } catch (err) { setError(err.message || "Could not request a password reset.") }
    finally { setLoading(false) }
  }

  return <main className="min-h-[calc(100vh-64px)] bg-canvas px-5 py-12"><section className="mx-auto max-w-md rounded-2xl border border-ink-200 bg-white p-8"><h1 className="text-2xl font-bold">Reset your password</h1><p className="mt-2 text-sm text-gray-600">We’ll email you a secure reset link.</p><form onSubmit={submit} className="mt-6 space-y-4"><label className="block text-sm font-medium">Email<input required type="email" autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)} className="mt-2 min-h-11 w-full rounded-lg border border-ink-200 px-3 py-2" /></label>{error && <p role="alert" className="text-sm text-red-700">{error}</p>}{message && <p role="status" className="text-sm text-green-700">{message}</p>}<button disabled={loading} className="min-h-11 w-full rounded-lg bg-brand-600 px-4 py-3 font-semibold text-white disabled:opacity-50">{loading ? "Sending…" : "Send reset link"}</button></form><button onClick={()=>navigate("/login")} className="mt-5 text-sm font-semibold hover:underline">Back to login</button></section></main>
}
