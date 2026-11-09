import { useEffect, useMemo, useRef, useState } from "react"
import { Link } from "react-router-dom"
import Card from "../components/ui/Card"
import Button from "../components/ui/Button"
import { archiveCandidateApplication, getCandidateApplications, updateCandidateApplication, updateCandidateProfileConsent, unsaveCandidateOpportunity, getMyResumes, listResumeVersions, applyToSavedOpportunity } from "../services/api"

const STATUS_ORDER = ["saved", "applied", "assessment", "interview", "offer", "rejected", "withdrawn"]

const STATUS_LABELS = {
  saved: "Saved",
  applied: "Applied",
  assessment: "Assessment",
  submitted: "Submitted",
  in_review: "In review",
  interview: "Interview",
  offer: "Offer",
  rejected: "Rejected",
  withdrawn: "Withdrawn",
}

function formatStatus(status) {
  return STATUS_LABELS[status] || status?.replaceAll("_", " ") || "Unknown"
}

function statusBucket(status) {
  if (status === "submitted") return "applied"
  if (status === "in_review") return "assessment"
  return status
}

function formatDate(value) {
  if (!value) return "—"
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" })
}

function ApplicationsPage() {
  const [rows, setRows] = useState(null)
  const [error, setError] = useState("")
  const [view, setView] = useState("table")
  const [search, setSearch] = useState("")
  const [statusFilter, setStatusFilter] = useState("all")
  const [draggingId, setDraggingId] = useState(null)
  const [includeArchived, setIncludeArchived] = useState(false)
  const [retryCount, setRetryCount] = useState(0)
  const [editing, setEditing] = useState(null)
  const [draftNotes, setDraftNotes] = useState("")
  const [draftFollowUp, setDraftFollowUp] = useState("")
  const [applyTarget, setApplyTarget] = useState(null)
  const [approvedVersions, setApprovedVersions] = useState([])
  const [selectedVersionId, setSelectedVersionId] = useState("")
  const [loadingVersions, setLoadingVersions] = useState(false)
  const [applying, setApplying] = useState(false)
  const [consentBusy, setConsentBusy] = useState(false)
  const dialogRef = useRef(null)
  const dialogTriggerRef = useRef(null)
  const dialogOpen = Boolean(applyTarget || editing)

  useEffect(() => {
    if (!dialogOpen) return undefined

    const dialog = dialogRef.current
    const getFocusableElements = () => Array.from(
      dialog?.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])') || []
    ).filter((element) => element.getAttribute("aria-hidden") !== "true")

    getFocusableElements()[0]?.focus()

    const handleDialogKeyDown = (event) => {
      if (event.key === "Escape") {
        if (applying) return
        event.preventDefault()
        setApplyTarget(null)
        setEditing(null)
        return
      }

      if (event.key !== "Tab") return
      const focusable = getFocusableElements()
      if (!focusable.length) {
        event.preventDefault()
        return
      }

      const first = focusable[0]
      const last = focusable[focusable.length - 1]
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault()
        last.focus()
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault()
        first.focus()
      }
    }

    document.addEventListener("keydown", handleDialogKeyDown)
    return () => {
      document.removeEventListener("keydown", handleDialogKeyDown)
      dialogTriggerRef.current?.focus()
      dialogTriggerRef.current = null
    }
  }, [dialogOpen, applying])

  useEffect(() => {
    let active = true

    const loadApplications = async () => {
      try {
        setError("")
        const data = await getCandidateApplications({
          q: search || undefined,
          status: statusFilter === "all" ? undefined : statusFilter,
          includeArchived,
        })
        if (active) setRows(data || [])
      } catch (e) {
        if (active) {
          setRows([])
          setError(e.message)
        }
      }
    }

    void loadApplications()

    return () => {
      active = false
    }
  }, [search, statusFilter, includeArchived, retryCount])

  const filteredRows = useMemo(() => {
    if (!rows) return []
    if (!search.trim() && statusFilter === "all") return rows
    const needle = search.trim().toLowerCase()
    return rows.filter((item) => {
      const matchesSearch = !needle || [item.job_title, item.job_company, item.notes].some((value) => String(value || "").toLowerCase().includes(needle))
      const matchesStatus = statusFilter === "all" || statusBucket(item.status) === statusFilter
      return matchesSearch && matchesStatus
    })
  }, [rows, search, statusFilter])

  const grouped = useMemo(() => {
    return STATUS_ORDER.reduce((accumulator, status) => {
      accumulator[status] = filteredRows.filter((row) => statusBucket(row.status) === status)
      return accumulator
    }, {})
  }, [filteredRows])

  const handleStatusChange = async (applicationId, nextStatus) => {
    try {
      setError("")
      const updated = await updateCandidateApplication(applicationId, { status: nextStatus })
      setRows((current) => current?.map((row) => row.id === updated.id ? updated : row) || [])
    } catch (e) {
      setError(e.message)
    }
  }

  const openDetails = (item) => {
    dialogTriggerRef.current = document.activeElement
    setEditing(item)
    setDraftNotes(item.notes || "")
    setDraftFollowUp(item.follow_up_at ? new Date(item.follow_up_at).toISOString().slice(0, 10) : "")
  }

  const saveDetails = async () => {
    try {
      setError("")
      const updated = await updateCandidateApplication(editing.id, {
        notes: draftNotes,
        follow_up_at: draftFollowUp ? new Date(`${draftFollowUp}T12:00:00`).toISOString() : null,
      })
      setRows((current) => current?.map((row) => row.id === updated.id ? updated : row) || [])
      setEditing(null)
    } catch (e) {
      setError(e.message)
    }
  }

  const updateProfileConsent = async () => {
    if (!editing) return
    const enabled = !editing.profile_sharing_enabled
    try {
      setConsentBusy(true)
      setError("")
      const result = await updateCandidateProfileConsent(editing.id, enabled)
      const updated = {
        ...editing,
        profile_sharing_enabled: result.enabled,
        profile_sharing_updated_at: result.updated_at,
      }
      setEditing(updated)
      setRows((current) => current?.map((row) => row.id === updated.id ? updated : row) || [])
    } catch (e) {
      setError(e.message || "Unable to update profile sharing consent.")
    } finally {
      setConsentBusy(false)
    }
  }

  const archive = async (applicationId) => {
    try {
      setError("")
      await archiveCandidateApplication(applicationId)
      if (!includeArchived) setRows((current) => current?.filter((row) => row.id !== applicationId) || [])
      else {
        const data = await getCandidateApplications({ q: search || undefined, status: statusFilter === "all" ? undefined : statusFilter, includeArchived: true })
        setRows(data || [])
      }
    } catch (e) {
      setError(e.message)
    }
  }

  const unsave = async (applicationId) => {
    try {
      setError("")
      await unsaveCandidateOpportunity(applicationId)
      setRows((current) => current?.filter((row) => row.id !== applicationId) || [])
    } catch (e) {
      setError(e.message)
    }
  }

  const openApply = async (item) => {
    dialogTriggerRef.current = document.activeElement
    setApplyTarget(item)
    setApprovedVersions([])
    setSelectedVersionId("")
    setLoadingVersions(true)
    setError("")
    try {
      const resumeData = await getMyResumes()
      const resumes = resumeData.resumes || []
      const versionGroups = await Promise.all(resumes.map((resume) => listResumeVersions(resume.resume_id)))
      const matching = versionGroups.flat().filter((version) => {
        const sameTarget = item.job_posting_id != null
          ? Number(version.job_posting_id) === Number(item.job_posting_id)
          : String(version.external_job_id || "") === String(item.external_job_id || "")
        return sameTarget && version.approval_status === "approved" && Boolean(version.approved_at)
      })
      setApprovedVersions(matching)
      if (matching.length) setSelectedVersionId(String(matching[0].id))
    } catch (e) {
      setError(e.message || "Could not load approved resume versions.")
      setApplyTarget(null)
    } finally {
      setLoadingVersions(false)
    }
  }

  const submitSavedApplication = async () => {
    if (!applyTarget || !selectedVersionId) return
    try {
      setApplying(true)
      setError("")
      const updated = await applyToSavedOpportunity(applyTarget.id, Number(selectedVersionId))
      setRows((current) => current?.map((row) => row.id === updated.id ? updated : row) || [])
      setApplyTarget(null)
    } catch (e) {
      setError(e.message || "Could not apply to this opportunity.")
    } finally {
      setApplying(false)
    }
  }

  const cardStyle = {
    saved: "bg-slate-100 text-slate-800",
    applied: "bg-emerald-100 text-emerald-800",
    assessment: "bg-amber-100 text-amber-800",
    interview: "bg-sky-100 text-sky-800",
    offer: "bg-violet-100 text-violet-800",
    rejected: "bg-rose-100 text-rose-800",
    withdrawn: "bg-ink-100 text-ink-700",
  }

  return <main className="mx-auto max-w-6xl space-y-5 px-4 py-8">
    <header className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
      <div>
        <h1 className="text-3xl font-bold text-ink-950">Applications</h1>
        <p className="mt-2 text-sm text-ink-600">Track your opportunities from saved to offer, with the same records powering both views.</p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex rounded-xl border border-ink-200 bg-white p-1">
          <button type="button" aria-pressed={view === "table"} className={`rounded-lg px-3 py-1.5 text-sm font-medium ${view === "table" ? "bg-brand-50 text-brand-700" : "text-ink-600"}`} onClick={() => setView("table")}>Table</button>
          <button type="button" aria-pressed={view === "kanban"} className={`rounded-lg px-3 py-1.5 text-sm font-medium ${view === "kanban" ? "bg-brand-50 text-brand-700" : "text-ink-600"}`} onClick={() => setView("kanban")}>Kanban</button>
        </div>
        <Link to="/dashboard"><Button variant="secondary">Back to matches</Button></Link>
      </div>
    </header>

    <section className="rounded-2xl border border-ink-200 bg-white p-4 shadow-sm">
      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <label className="w-full md:max-w-xs">
          <span className="sr-only">Search applications</span>
          <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search company, title, notes" className="w-full rounded-lg border border-ink-200 bg-white px-3 py-2 text-sm text-ink-900 placeholder:text-ink-400 focus:border-brand-300 focus:outline-none" />
        </label>
        <label className="flex items-center gap-2 text-sm text-ink-600">
          <span>Status</span>
          <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} className="rounded-lg border border-ink-200 bg-white px-2.5 py-2 text-sm text-ink-900">
            <option value="all">All</option>
            {STATUS_ORDER.map((status) => <option key={status} value={status}>{formatStatus(status)}</option>)}
          </select>
        </label>
        <label className="flex items-center gap-2 text-sm text-ink-600">
          <input type="checkbox" checked={includeArchived} onChange={(event) => setIncludeArchived(event.target.checked)} />
          Include archived
        </label>
      </div>
    </section>

    {error && <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-rose-50 p-3 text-sm text-rose-800"><span>{error}</span><Button variant="secondary" size="sm" onClick={() => { setRows(null); setRetryCount((count) => count + 1) }}>Retry</Button></div>}

    {rows === null ? <p role="status" className="text-sm text-ink-600">Loading applications…</p> : error && rows.length === 0 ? null : rows.length === 0 ? <Card className="p-6 text-sm text-ink-600">No applications yet. Tailor and approve a resume for an open recruiter posting before applying.</Card> : view === "table" ? (
      <Card className="overflow-hidden p-0">
        <div className="overflow-x-auto">
          <table className="min-w-full text-left text-sm">
            <thead className="bg-ink-50 text-ink-700">
              <tr>
                <th className="px-4 py-3 font-medium">Company</th>
                <th className="px-4 py-3 font-medium">Job title</th>
                <th className="px-4 py-3 font-medium">Applied date</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Resume version</th>
                <th className="px-4 py-3 font-medium">Follow-up</th>
                <th className="px-4 py-3 font-medium">Last activity</th>
                <th className="px-4 py-3 font-medium">Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredRows.map((item) => (
                <tr key={item.id} className="border-t border-ink-200 text-ink-800">
                  <td className="px-4 py-3 font-medium">{item.job_company || "Company"}</td>
                  <td className="px-4 py-3">{item.job_title}</td>
                  <td className="px-4 py-3">{statusBucket(item.status) === "saved" ? "Not applied" : formatDate(item.submitted_at)}</td>
                  <td className="px-4 py-3"><label className="sr-only" htmlFor={`application-status-${item.id}`}>Change {item.job_title} status</label><select id={`application-status-${item.id}`} value={statusBucket(item.status)} onChange={(event) => handleStatusChange(item.id, event.target.value)} className={`rounded-full px-2.5 py-1 text-xs font-semibold ${cardStyle[statusBucket(item.status)] || "bg-ink-100 text-ink-700"}`}>{(statusBucket(item.status) === "saved" ? ["saved"] : STATUS_ORDER.filter((option) => option !== "saved")).map((option) => <option key={option} value={option}>{formatStatus(option)}</option>)}</select></td>
                  <td className="px-4 py-3">{item.resume_version_id ? `v${item.resume_version_id}` : "Not selected"}</td>
                  <td className="px-4 py-3">{formatDate(item.follow_up_at)}</td>
                  <td className="px-4 py-3">{formatDate(item.last_activity_at || item.updated_at)}</td>
                  <td className="px-4 py-3"><div className="flex gap-2"><Button size="sm" variant="secondary" onClick={() => openDetails(item)}>Details</Button>{item.status === "saved" && !item.archived_at && <><Button size="sm" onClick={() => openApply(item)}>Apply</Button><Button size="sm" variant="secondary" onClick={() => unsave(item.id)}>Unsave</Button></>}{!item.archived_at && <Button size="sm" variant="secondary" onClick={() => archive(item.id)}>Archive</Button>}</div></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    ) : (
      <div className="grid gap-4 xl:grid-cols-7">
        {STATUS_ORDER.map((status) => (
          <div key={status} aria-label={`${formatStatus(status)} applications`} className="min-w-0 rounded-2xl border border-ink-200 bg-white p-3 shadow-sm" onDragOver={(event) => event.preventDefault()} onDrop={async (event) => { event.preventDefault(); if (draggingId) { const dragged = rows?.find((row) => row.id === draggingId); if (dragged && statusBucket(dragged.status) !== "saved") await handleStatusChange(draggingId, status); setDraggingId(null) } }}>
            <div className="mb-3 flex items-center justify-between">
              <span className={`inline-flex rounded-full px-2 py-1 text-xs font-semibold ${cardStyle[status]}`}>{formatStatus(status)}</span>
              <span className="text-xs text-ink-500">{grouped[status]?.length ?? 0}</span>
            </div>
            <div className="space-y-3">
              {(grouped[status] || []).map((item) => (
                <div key={item.id} draggable={statusBucket(item.status) !== "saved"} onDragStart={() => { if (statusBucket(item.status) !== "saved") setDraggingId(item.id) }} className="rounded-xl border border-ink-200 bg-ink-50 p-3 text-sm text-ink-800 shadow-sm">
                  <div className="font-semibold text-ink-900">{item.job_title}</div>
                  <div className="mt-1 text-ink-600">{item.job_company || "Company"}</div>
                  <div className="mt-2 text-xs text-ink-500">{statusBucket(item.status) === "saved" ? "Not applied" : `Applied ${formatDate(item.submitted_at)}`}</div>
                  <div className="mt-2 text-xs text-ink-500">Follow-up {formatDate(item.follow_up_at)}</div>
                  {item.notes && <p className="mt-2 line-clamp-3 text-xs text-ink-600">{item.notes}</p>}
                  <label className="mt-3 block text-xs text-ink-600">Move to
                    <select aria-label={`Change ${item.job_title} status`} value={statusBucket(item.status)} onChange={(event) => handleStatusChange(item.id, event.target.value)} className="mt-1 w-full rounded-md border border-ink-200 bg-white px-2 py-1.5">
                      {(statusBucket(item.status) === "saved" ? ["saved"] : STATUS_ORDER.filter((option) => option !== "saved")).map((option) => <option key={option} value={option}>{formatStatus(option)}</option>)}
                    </select>
                  </label>
                  {item.status === "saved" && !item.archived_at && <Button size="sm" className="mt-2 w-full" onClick={() => openApply(item)}>Apply with approved resume</Button>}
                  <Button size="sm" variant="secondary" className="mt-2 w-full" onClick={() => openDetails(item)}>Details</Button>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    )}

    {applyTarget && <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onMouseDown={(event) => { if (event.target === event.currentTarget && !applying) setApplyTarget(null) }}>
      <section ref={dialogRef} role="dialog" aria-modal="true" aria-labelledby="apply-saved-title" className="w-full max-w-lg rounded-xl bg-white p-5 shadow-xl">
        <div className="flex items-start justify-between gap-3">
          <div><h2 id="apply-saved-title" className="text-xl font-semibold text-ink-950">Apply to {applyTarget.job_title}</h2><p className="mt-1 text-sm text-ink-600">{applyTarget.job_company || "Company"}</p></div>
          <button type="button" aria-label="Close apply dialog" disabled={applying} onClick={() => setApplyTarget(null)} className="rounded-md px-2 py-1 text-ink-600 hover:bg-ink-100">×</button>
        </div>
        {loadingVersions ? <p role="status" className="mt-5 text-sm text-ink-600">Finding approved resume versions for this exact job…</p> : approvedVersions.length ? <>
          <label className="mt-5 block text-sm font-medium text-ink-800">Approved resume version
            <select value={selectedVersionId} onChange={(event) => setSelectedVersionId(event.target.value)} className="mt-2 w-full rounded-lg border border-ink-200 bg-white px-3 py-2.5">
              {approvedVersions.map((version) => <option key={version.id} value={version.id}>{version.variant_name} · v{version.version_number} · approved {formatDate(version.approved_at)}</option>)}
            </select>
          </label>
          <p className="mt-3 text-xs leading-5 text-ink-500">Only approved versions created for this exact job are eligible. Applying updates this saved record; it does not submit an application to an external employer.</p>
        </> : <div className="mt-5 rounded-lg bg-amber-50 p-4 text-sm text-amber-900">No approved resume version exists for this exact job yet. Create, review, and approve a job-specific version before applying.</div>}
        <div className="mt-6 flex justify-end gap-2"><Button variant="secondary" disabled={applying} onClick={() => setApplyTarget(null)}>Cancel</Button><Button disabled={loadingVersions || !selectedVersionId || applying} onClick={submitSavedApplication}>{applying ? "Applying…" : "Confirm application"}</Button></div>
      </section>
    </div>}

    {editing && <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onMouseDown={(event) => { if (event.target === event.currentTarget) setEditing(null) }}>
      <section ref={dialogRef} role="dialog" aria-modal="true" aria-labelledby="application-details-title" className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-xl bg-white p-5 shadow-xl">
        <div className="flex items-start justify-between gap-3"><div><h2 id="application-details-title" className="text-xl font-semibold text-ink-950">{editing.job_title}</h2><p className="mt-1 text-sm text-ink-600">{editing.job_company || "Company"} · {formatStatus(editing.status)}</p></div><button type="button" aria-label="Close application details" onClick={() => setEditing(null)} className="rounded-md px-2 py-1 text-ink-600 hover:bg-ink-100">×</button></div>
        <label className="mt-5 block text-sm font-medium text-ink-800">Notes<textarea value={draftNotes} onChange={(event) => setDraftNotes(event.target.value)} maxLength={2000} rows={4} className="mt-1 w-full rounded-lg border border-ink-200 p-3 text-sm" /></label>
        <label className="mt-4 block text-sm font-medium text-ink-800">Next follow-up<input type="date" value={draftFollowUp} onChange={(event) => setDraftFollowUp(event.target.value)} className="mt-1 block rounded-lg border border-ink-200 px-3 py-2 text-sm" /></label>
        {editing.job_posting_id && editing.status !== "saved" && <section aria-label="Recruiter profile sharing" className="mt-5 rounded-lg border border-ink-200 p-4">
          <h3 className="text-sm font-semibold text-ink-900">Profile sharing for this job</h3>
          <p className="mt-1 text-sm text-ink-600">Your submitted resume remains available under the application. This separate, optional consent shares your profile summary, location, phone, and professional links with the recruiter who owns this job. You can revoke access at any time.</p>
          <p role="status" className="mt-2 text-sm font-medium">{editing.profile_sharing_enabled ? "Profile sharing is on for this application." : "Profile sharing is off."}</p>
          {(editing.profile_sharing_enabled || !["rejected", "offer", "withdrawn"].includes(editing.status)) && <Button variant="secondary" size="sm" disabled={consentBusy} onClick={updateProfileConsent} className="mt-3">
            {consentBusy ? "Saving…" : editing.profile_sharing_enabled ? "Revoke profile sharing" : "Allow profile sharing"}
          </Button>}
        </section>}
        <h3 className="mt-5 text-sm font-semibold text-ink-800">Status history</h3>
        <ol className="mt-2 space-y-1 text-sm text-ink-600">{(editing.status_history || []).map((entry, index) => <li key={`${entry.changed_at}-${index}`}>{formatStatus(entry.status)} · {formatDate(entry.changed_at)}</li>)}</ol>
        <div className="mt-5 flex justify-end gap-2"><Button variant="secondary" onClick={() => setEditing(null)}>Cancel</Button><Button onClick={saveDetails}>Save details</Button></div>
      </section>
    </div>}
  </main>
}

export default ApplicationsPage
