import { useNavigate } from "react-router-dom"

export default function ForgotPassword() {
  const navigate = useNavigate()

  return <main className="min-h-[calc(100vh-64px)] bg-canvas px-5 py-12"><section className="mx-auto max-w-md rounded-2xl border border-ink-200 bg-white p-8"><h1 className="text-2xl font-bold">Password recovery</h1><p role="status" className="mt-3 text-sm text-gray-700">Email delivery is not configured for local JWT authentication. Contact the system administrator to recover access.</p><button onClick={()=>navigate("/login")} className="mt-5 text-sm font-semibold hover:underline">Back to login</button></section></main>
}
