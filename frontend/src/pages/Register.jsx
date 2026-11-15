import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { registerUser } from "../services/api"

function Register() {
  const navigate = useNavigate()
  const [form,setForm] = useState({name:"",email:"",password:"",confirmPassword:"",role:"candidate"})
  const [loading,setLoading] = useState(false); const [error,setError] = useState(""); const [success,setSuccess] = useState("")
  const handleChange = e => { setForm({...form,[e.target.name]:e.target.value}); setError(""); setSuccess("") }
  const handleSubmit = async event => {
    event.preventDefault(); setError(""); setSuccess("")
    if (!form.name.trim() || !form.email.trim()) return setError("Please enter your name and email.")
    if (form.password.length < 8) return setError("Password must contain at least 8 characters.")
    if (form.password !== form.confirmPassword) return setError("Passwords do not match.")
    try {
      setLoading(true)
      await registerUser({ name: form.name.trim(), email: form.email.trim(), password: form.password, role: form.role })
      setSuccess("Account created. You can now sign in.")
      window.setTimeout(()=>navigate("/login",{replace:true}),1600)
    } catch (err) { setError(err.message || "Registration failed.") }
    finally { setLoading(false) }
  }
  return <div className="min-h-[calc(100vh-64px)] bg-canvas px-5 py-10 sm:px-6 sm:py-16"><div className="mx-auto max-w-md"><div className="rounded-2xl border border-ink-200 bg-white p-6 shadow-sm sm:p-8"><p className="text-sm font-semibold uppercase tracking-wider text-gray-500">CareerMatch AI</p><h1 className="mt-2 text-3xl font-bold text-gray-900">Create your account</h1><p className="mt-2 text-gray-600">Register as a candidate or recruiter.</p><form onSubmit={handleSubmit} className="mt-8 space-y-5"><label className="block text-sm font-medium text-gray-700">Full name<input required name="name" value={form.name} onChange={handleChange} autoComplete="name" className="mt-2 min-h-11 w-full rounded-lg border border-ink-200 px-3 py-2.5" /></label><label className="block text-sm font-medium text-gray-700">Email<input required type="email" name="email" value={form.email} onChange={handleChange} autoComplete="email" className="mt-2 min-h-11 w-full rounded-lg border border-ink-200 px-3 py-2.5" /></label><label className="block text-sm font-medium text-gray-700">Account type<select name="role" value={form.role} onChange={handleChange} className="mt-2 min-h-11 w-full rounded-lg border border-ink-200 bg-white px-3 py-2.5"><option value="candidate">Candidate</option><option value="recruiter">Recruiter</option></select></label><label className="block text-sm font-medium text-gray-700">Password<input required minLength={8} type="password" name="password" value={form.password} onChange={handleChange} autoComplete="new-password" className="mt-2 min-h-11 w-full rounded-lg border border-ink-200 px-3 py-2.5" /></label><label className="block text-sm font-medium text-gray-700">Confirm password<input required type="password" name="confirmPassword" value={form.confirmPassword} onChange={handleChange} autoComplete="new-password" className="mt-2 min-h-11 w-full rounded-lg border border-ink-200 px-3 py-2.5" /></label>{error && <div role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</div>}{success && <div role="status" className="rounded-lg bg-green-50 p-3 text-sm text-green-700">{success}</div>}<button type="submit" disabled={loading} className="min-h-11 w-full rounded-lg bg-brand-600 px-5 py-3 font-semibold text-white disabled:opacity-50">{loading ? "Creating account…" : "Create account"}</button></form><p className="mt-6 text-center text-sm text-gray-600">Already have an account? <button type="button" onClick={()=>navigate("/login")} className="font-semibold text-black hover:underline">Sign in</button></p></div></div></div>
}
export default Register
