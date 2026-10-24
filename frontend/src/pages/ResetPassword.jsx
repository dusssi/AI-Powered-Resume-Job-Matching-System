import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { requireSupabase } from "../services/supabase"

export default function ResetPassword() {
  const [password, setPassword] = useState("")
  const [confirm, setConfirm] = useState("")
  const [message, setMessage] = useState("")
  const [error, setError] = useState("")
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()

  async function submit(event) {
    event.preventDefault(); setError(""); setMessage("")
    if (password.length < 8) return setError("Use at least 8 characters for your password.")
    if (password !== confirm) return setError("Passwords do not match.")
    setLoading(true)
    try {
      const { error: updateError } = await requireSupabase().auth.updateUser({ password })
      if (updateError) throw updateError
      setMessage("Password updated. You can now sign in with your new password.")
      await requireSupabase().auth.signOut()
      window.setTimeout(() => navigate("/login", { replace: true }), 800)
    } catch (err) { setError(err.message || "Could not update password.") }
    finally { setLoading(false) }
  }

  return <main className="min-h-[calc(100vh-64px)] bg-canvas px-5 py-12"><section className="mx-auto max-w-md rounded-2xl border border-ink-200 bg-white p-8"><h1 className="text-2xl font-bold">Choose a new password</h1><form onSubmit={submit} className="mt-6 space-y-4"><label className="block text-sm font-medium">New password<input required minLength={8} type="password" autoComplete="new-password" value={password} onChange={e=>setPassword(e.target.value)} className="mt-2 min-h-11 w-full rounded-lg border border-ink-200 px-3 py-2" /></label><label className="block text-sm font-medium">Confirm password<input required type="password" autoComplete="new-password" value={confirm} onChange={e=>setConfirm(e.target.value)} className="mt-2 min-h-11 w-full rounded-lg border border-ink-200 px-3 py-2" /></label>{error && <p role="alert" className="text-sm text-red-700">{error}</p>}{message && <p role="status" className="text-sm text-green-700">{message}</p>}<button disabled={loading} className="min-h-11 w-full rounded-lg bg-brand-600 px-4 py-3 font-semibold text-white disabled:opacity-50">{loading ? "Updating…" : "Update password"}</button></form></section></main>
}
