import { useState } from "react"
import { Link, useLocation, useNavigate } from "react-router-dom"
import { useAuth } from "../context/authContext"
import { bootstrapSupabaseUser } from "../services/api"
import { requireSupabase } from "../services/supabase"

function Login() {
  const navigate = useNavigate(); const location = useLocation(); const { login } = useAuth()
  const [form, setForm] = useState({email:"",password:""}); const [loading,setLoading] = useState(false); const [error,setError] = useState("")
  const handleChange = e => { setForm({...form,[e.target.name]:e.target.value}); setError("") }
  const handleSubmit = async event => {
    event.preventDefault()
    if (!form.email.trim() || !form.password) { setError("Enter your email and password."); return }
    try {
      setLoading(true); setError("")
      const {data,error:authError} = await requireSupabase().auth.signInWithPassword({email:form.email.trim(),password:form.password})
      if (authError) throw authError
      if (!data.session) throw new Error("Sign-in did not create a session. Verify your email and try again.")
      const user = await bootstrapSupabaseUser(data.session.access_token, data.user?.user_metadata?.name || "")
      login(user,data.session.access_token)
      const requested = location.state?.from; const isRecruiter = user?.role === "recruiter"
      const canReturn = typeof requested === "string" && (isRecruiter ? requested.startsWith("/recruiter") : !requested.startsWith("/recruiter"))
      navigate(canReturn ? requested : isRecruiter ? "/recruiter" : "/upload-resume", {replace:true})
    } catch (err) { setError(err.message || "Login failed.") }
    finally { setLoading(false) }
  }
  return <div className="min-h-[calc(100vh-64px)] bg-canvas px-5 py-10 sm:px-6 sm:py-16"><div className="mx-auto max-w-md"><div className="rounded-2xl border border-ink-200 bg-white p-6 shadow-sm sm:p-8"><p className="text-sm font-semibold uppercase tracking-wider text-gray-500">CareerMatch AI</p><h1 className="mt-2 text-3xl font-bold text-gray-900">Welcome back</h1><p className="mt-2 text-gray-600">Sign in to continue to your AI-powered job matching.</p>{location.state?.sessionExpired && <p role="alert" className="mt-6 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">Your session expired. Please sign in again.</p>}<form onSubmit={handleSubmit} className="mt-8 space-y-5"><label htmlFor="login-email" className="block text-sm font-medium text-gray-700">Email<input id="login-email" required type="email" name="email" value={form.email} onChange={handleChange} autoComplete="email" placeholder="you@example.com" className="mt-2 min-h-11 w-full rounded-lg border border-ink-200 bg-white px-3 py-2.5" /></label><label htmlFor="login-password" className="block text-sm font-medium text-gray-700">Password<input id="login-password" required type="password" name="password" value={form.password} onChange={handleChange} autoComplete="current-password" className="mt-2 min-h-11 w-full rounded-lg border border-ink-200 bg-white px-3 py-2.5" /></label>{error && <div role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</div>}<button type="submit" disabled={loading} className="min-h-11 w-full rounded-lg bg-brand-600 px-5 py-3 font-semibold text-white disabled:opacity-50">{loading ? "Signing in…" : "Sign in"}</button></form><p className="mt-4 text-right text-sm"><Link className="font-semibold hover:underline" to="/forgot-password">Forgot password?</Link></p><p className="mt-6 text-center text-sm text-gray-600">Don’t have an account? <button type="button" onClick={()=>navigate("/register")} className="font-semibold text-black hover:underline">Create account</button></p></div></div></div>
}
export default Login
