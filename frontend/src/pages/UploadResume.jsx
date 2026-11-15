import { useRef, useState } from "react"
import { useNavigate } from "react-router-dom"
import { uploadResume } from "../services/api"


function UploadResume() {
  const [file, setFile] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")
  const fileInputRef = useRef(null)

  const navigate = useNavigate()


  const handleFileChange = (event) => {
    const selectedFile = event.target.files?.[0]

    setError("")

    if (!selectedFile) {
      setFile(null)
      return
    }

    const name = selectedFile.name.toLowerCase()
    const isPdf = selectedFile.type === "application/pdf" && name.endsWith(".pdf")
    const isDocx = name.endsWith(".docx") && (
      !selectedFile.type
      || [
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/octet-stream",
      ].includes(selectedFile.type)
    )

    if (!isPdf && !isDocx) {
      setFile(null)
      setError("Please upload a PDF or DOCX resume.")
      return
    }

    setFile(selectedFile)
  }


  const handleUpload = async () => {
    if (!file) {
      setError("Please select your resume first.")
      return
    }

    try {
      setLoading(true)
      setError("")

      const data = await uploadResume(file)

      const resumeId =
        data.resume_id ??
        data.id ??
        data.resume?.id

      if (!resumeId) {
        throw new Error(
          "Resume was uploaded, but no resume ID was returned."
        )
      }

      navigate(`/dashboard?resume_id=${resumeId}`)

    } catch (err) {
      setError(
        err.message || "Failed to upload resume. Please try again."
      )

    } finally {
      setLoading(false)
    }
  }


  return (
    <div className="min-h-[calc(100vh-64px)] bg-canvas px-5 py-10 sm:px-6 sm:py-14">

      <div className="mx-auto max-w-2xl">

        <div className="rounded-2xl border border-ink-200 bg-white p-6 shadow-sm sm:p-8">

          {/* Header */}
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-gray-500">
              CareerMatch AI
            </p>

            <h1 className="mt-2 text-3xl font-bold tracking-tight text-gray-950">
              Upload Resume
            </h1>

            <p className="mt-2 text-gray-600">
              Upload your resume and let AI find the best matching live jobs.
            </p>
          </div>


          {/* Upload area */}
          <label
            htmlFor="resume"
            className="mt-8 flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-ink-300 bg-canvas px-6 py-14 text-center transition hover:border-brand-600 hover:bg-brand-50"
          >

            <div className="flex h-14 w-14 items-center justify-center rounded-xl bg-brand-600 text-xl font-bold text-white">
              PDF / DOCX
            </div>

            <p className="mt-5 font-semibold text-gray-900">
              Choose your resume
            </p>

            <p className="mt-1 text-sm text-gray-500">
              PDF or DOCX files · maximum 5 MB
            </p>

            <input
              id="resume"
              ref={fileInputRef}
              type="file"
              accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              aria-label="Choose a PDF or DOCX resume"
              onChange={handleFileChange}
              className="sr-only"
            />

          </label>


          {/* Selected file */}
          {file && (
            <div className="mt-4 flex items-center justify-between rounded-xl border border-gray-200 bg-white p-4">

              <div className="min-w-0">
                <p className="text-xs font-semibold uppercase tracking-wide text-gray-500">
                  Selected Resume
                </p>

                <p className="mt-1 truncate font-medium text-gray-900">
                  {file.name}
                </p>
              </div>

              <div className="ml-4 flex shrink-0 items-center gap-3">
                <span className="rounded-full bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-800">{file.name.toLowerCase().endsWith(".docx") ? "DOCX" : "PDF"} · {(file.size / (1024 * 1024)).toFixed(2)} MB</span>
                <button type="button" onClick={() => { setFile(null); if (fileInputRef.current) fileInputRef.current.value = "" }} className="text-sm font-medium text-ink-600 underline underline-offset-2 hover:text-ink-950">Remove</button>
              </div>

            </div>
          )}


          {/* Error */}
          {error && (
            <div role="alert" className="mt-4 rounded-xl border border-red-100 bg-red-50 p-4">

              <p className="text-sm font-medium text-red-700">
                {error}
              </p>

            </div>
          )}


          {/* Upload button */}
          <button
            type="button"
            onClick={handleUpload}
            disabled={loading || !file}
            className="mt-6 flex min-h-12 w-full items-center justify-center rounded-lg bg-brand-600 px-6 py-3.5 font-semibold text-white transition hover:bg-brand-700 disabled:cursor-not-allowed disabled:opacity-50"
          >

            {loading ? (
              <span className="flex items-center gap-3">

                <span className="h-5 w-5 animate-spin rounded-full border-2 border-gray-500 border-t-white" />

                Analyzing Resume...

              </span>
            ) : (
              "Upload & Find Jobs"
            )}

          </button>


          {/* Processing information */}
          <div className="mt-6 border-t border-gray-100 pt-5">

            <p className="text-center text-xs leading-5 text-gray-500">
              Your resume will be analyzed using NLP and AI-powered
              semantic matching to find relevant live job opportunities.
            </p>

          </div>

        </div>

      </div>

    </div>
  )
}


export default UploadResume