import { Link } from "react-router-dom"


function Home() {
  return (
    <div className="min-h-screen bg-gray-50">

      <main className="mx-auto flex max-w-7xl flex-col items-center px-6 py-24 text-center">

        <p className="mb-4 text-sm font-semibold uppercase tracking-wider text-gray-500">
          AI-Powered Recruitment
        </p>

        <h1 className="max-w-4xl text-5xl font-bold tracking-tight text-gray-900">
          Find the Right Job with

          <span className="block">
            AI-Powered Resume Matching
          </span>
        </h1>

        <p className="mt-6 max-w-2xl text-lg leading-8 text-gray-600">
          Upload your resume, extract your skills, and discover
          relevant job opportunities using semantic AI matching.
        </p>

        <div className="mt-10 flex gap-4">

          <Link
            to="/upload-resume"
            className="rounded-lg bg-black px-6 py-3 font-medium text-white transition hover:bg-gray-800"
          >
            Upload Resume
          </Link>

          <Link
            to="/login"
            className="rounded-lg border border-gray-300 bg-white px-6 py-3 font-medium text-gray-800 transition hover:bg-gray-100"
          >
            Login
          </Link>

        </div>

      </main>

    </div>
  )
}


export default Home