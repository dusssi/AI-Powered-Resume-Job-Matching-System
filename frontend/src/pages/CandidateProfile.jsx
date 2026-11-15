import { useCallback, useEffect, useRef, useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import { notifySessionExpired } from "../services/authService"
import BasicsForm from "../components/profile/BasicsForm"
import CollectionSection from "../components/profile/CollectionSection"
import PreferencesForm from "../components/profile/PreferencesForm"
import SkillsSection from "../components/profile/SkillsSection"
import {
  getProfile, getProfileOptions, isMissingProfileError, saveJobPreferences,
  saveProfileBasics,
} from "../services/profileService"
import { displayOption } from "../utils/profileForms"

const sections = [
  ["basics", "The essentials"], ["preferences", "Job preferences"],
  ["education", "Education"], ["experience", "Experience"],
  ["leadership", "Leadership"], ["projects", "Projects"],
  ["certifications", "Certifications"], ["languages", "Languages"],
  ["skills", "Skills"],
]

function CandidateProfile() {
  const navigate = useNavigate()
  const [options, setOptions] = useState(null)
  const [profile, setProfile] = useState(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState("")
  const [retryKey, setRetryKey] = useState(0)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState(null)
  const busyRef = useRef(false)

  // Clears storage *and* notifies the mounted provider, so the navbar and any
  // cached page stop showing candidate-only chrome the moment the session dies.
  const expireSession = useCallback(() => {
    notifySessionExpired()
    navigate("/login", {
      replace: true,
      state: { sessionExpired: true, from: "/profile" },
    })
  }, [navigate])

  useEffect(() => {
    let active = true
    const controller = new AbortController()

    async function load() {
      try {
        const [availableOptions, currentProfile] = await Promise.all([
          getProfileOptions({ signal: controller.signal }),
          getProfile({ signal: controller.signal }).catch((error) => {
            // First-time candidates have no profile yet. Only that
            // specific 404 is an empty state; every other 404 and API
            // failure keeps the page's retryable error UI.
            if (isMissingProfileError(error)) return null
            throw error
          }),
        ])
        if (!active) return
        setOptions(availableOptions)
        setProfile(currentProfile)
        setLoadError("")
      } catch (error) {
        if (!active || error?.name === "AbortError") return
        if (error?.status === 401) expireSession()
        else setLoadError(error.message || "Unable to load your profile.")
      } finally {
        if (active) setLoading(false)
      }
    }

    load()
    return () => { active = false; controller.abort() }
  }, [retryKey, expireSession])

  async function onMutate(action, successMessage) {
    if (busyRef.current) throw new Error("Please wait for the current save to finish.")
    busyRef.current = true
    setBusy(true)
    setNotice(null)
    let written = false
    try {
      await action()
      written = true
      // Mutation responses for children do not contain completeness. Only
      // the backend's fresh ProfileOut may update the score and child lists.
      const updated = await getProfile()
      setProfile(updated)
      setNotice({ kind: "success", text: successMessage })
      return updated
    } catch (error) {
      if (error?.status === 401) expireSession()
      else {
        const uncertain = error?.status === 0 || (error?.status >= 200 && error?.status < 300)
        setNotice({
          kind: "error",
          needsReload: written || uncertain || error?.status === 404,
          text: written
            ? `The change was sent, but the profile could not be refreshed. Reload to check it. ${error.message}`
            : uncertain
              ? "The connection was lost while saving. The change may have succeeded; reload to check before trying again."
              : error.message || "Unable to save your changes. Please try again.",
        })
      }
      throw error
    } finally {
      busyRef.current = false
      setBusy(false)
    }
  }

  function retryLoad() {
    setLoading(true)
    setLoadError("")
    setNotice(null)
    setRetryKey((current) => current + 1)
  }

  function reloadAfterSave() {
    if (window.confirm("Reload the profile? Unsaved form edits will be lost.")) retryLoad()
  }

  const completeness = profile?.completeness

  return (
    <div className="min-h-screen bg-ink-50 pb-16">
      <main id="profile-main" tabIndex={-1} className="mx-auto max-w-7xl scroll-mt-24 px-4 pt-6 outline-none focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600 sm:px-6 sm:pt-9 lg:px-8">
        <header className="relative overflow-hidden rounded-2xl bg-ink-950 px-6 py-9 text-white sm:px-10 sm:py-12">
          <div className="relative max-w-3xl">
            <p className="text-xs font-bold uppercase tracking-[0.2em] text-brand-300">Your candidate space</p>
            <h1 className="mt-3 text-3xl font-bold tracking-tight sm:text-4xl">Your story. Your next move.</h1>
            <p className="mt-4 max-w-2xl text-sm leading-7 text-ink-300 sm:text-base">
              Keep your experience, skills and ambitions in one place. Update each section when you are ready.
            </p>
            <div className="mt-6 flex flex-wrap gap-3 text-sm font-medium">
              <Link to="/dashboard" className="rounded-xl bg-white px-4 py-2.5 text-ink-900 hover:bg-ink-100">View dashboard</Link>
              <Link to="/upload-resume" className="rounded-xl border border-ink-500 px-4 py-2.5 text-white hover:border-white">Upload a resume</Link>
            </div>
          </div>
        </header>

        {loading && (
          <div role="status" className="mt-8 rounded-2xl border border-ink-200 bg-white px-6 py-14 text-center text-ink-700">
            <span aria-hidden="true" className="mx-auto block size-9 animate-spin rounded-full border-4 border-ink-200 border-t-brand-700" />
            <span className="mt-4 block font-medium">Loading your profile...</span>
          </div>
        )}

        {!loading && loadError && (
          <div role="alert" className="mt-8 rounded-2xl border border-red-200 bg-red-50 p-6 text-red-900">
            <h2 className="font-bold">We couldn't load your profile</h2>
            <p className="mt-2 text-sm">{loadError}</p>
            <button type="button" onClick={retryLoad} className="mt-4 rounded-lg bg-red-800 px-4 py-2 text-sm font-semibold text-white hover:bg-red-900">Try again</button>
          </div>
        )}

        {!loading && !loadError && options && (
          <div className="mt-8 grid items-start gap-6 lg:grid-cols-[minmax(0,250px)_minmax(0,1fr)]">
            <aside className="space-y-5 lg:sticky lg:top-6">
              <div className="rounded-2xl border border-ink-200 bg-white p-5 shadow-sm">
                <p className="text-xs font-bold uppercase tracking-widest text-ink-500">Profile completeness</p>
                <p className="mt-3 text-3xl font-bold tracking-tight text-ink-950">
                  {completeness ? `${completeness.percent}%` : "Not started"}
                </p>
                {completeness && (
                  <>
                    <progress className="mt-4 w-full accent-brand-700" value={completeness.percent} max="100" aria-label="Profile completeness" />
                    {completeness.missing_sections.length > 0 ? (
                      <p className="mt-3 text-xs leading-5 text-ink-600">
                        Still to add: {completeness.missing_sections.map(displayOption).join(", ")}.
                      </p>
                    ) : (
                      <p className="mt-3 text-xs text-brand-800">All available sections are complete.</p>
                    )}
                  </>
                )}
                {!completeness && <p className="mt-3 text-xs leading-5 text-ink-600">Save a section to see the server's progress score.</p>}
                <p className="mt-3 border-t border-ink-100 pt-3 text-xs text-ink-500">The current backend score has an 83% ceiling; it is never calculated in your browser.</p>
              </div>
              <nav aria-label="Profile sections" className="rounded-2xl border border-ink-200 bg-white p-3 shadow-sm">
                <p className="px-3 py-2 text-xs font-bold uppercase tracking-widest text-ink-500">Jump to</p>
                {sections.map(([id, label]) => (
                  <a key={id} href={`#${id}`}
                    className="block rounded-lg px-3 py-2 text-sm font-medium text-ink-700 hover:bg-brand-50 hover:text-brand-900">{label}</a>
                ))}
              </nav>
            </aside>

            <div className="min-w-0 space-y-6">
              {!profile && (
                <div role="status" className="rounded-2xl border border-brand-200 bg-brand-50 p-5 text-sm text-brand-950">
                  <strong>No profile yet.</strong> Save your basics or add an entry below to create one. Nothing has been imported from a resume.
                </div>
              )}
              {notice && (
                <div role={notice.kind === "error" ? "alert" : "status"}
                  className={`rounded-xl border px-5 py-4 text-sm font-medium ${notice.kind === "error"
                    ? "border-red-200 bg-red-50 text-red-900" : "border-brand-200 bg-brand-50 text-brand-900"}`}>
                  {notice.text}
                  {notice.needsReload && <button type="button" onClick={reloadAfterSave} className="ml-3 underline">Reload profile</button>}
                </div>
              )}
              <BasicsForm profile={profile} options={options} busy={busy}
                onSave={(body) => onMutate(() => saveProfileBasics(body), "Basics saved.")} />
              <PreferencesForm profile={profile} options={options} busy={busy}
                onSave={(body) => onMutate(() => saveJobPreferences(body), "Preferences saved.")} />
              {(["education", "experience", "leadership", "projects", "certifications", "languages"]).map((collection, index) => (
                <CollectionSection key={collection} collection={collection}
                  items={profile?.[collection] ?? []} options={options} busy={busy}
                  number={String(index + 3).padStart(2, "0")} onMutate={onMutate} />
              ))}
              <SkillsSection profile={profile} options={options} busy={busy}
                onMutate={onMutate} onAuthError={expireSession} />
            </div>
          </div>
        )}
      </main>
    </div>
  )
}

export default CandidateProfile
