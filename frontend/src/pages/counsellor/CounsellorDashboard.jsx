import { useEffect, useState } from 'react'
import { ClipboardCheck, MessageSquareText, Route, Users, X } from 'lucide-react'
import Alert from '../../components/ui/Alert'
import Button from '../../components/ui/Button'
import Card from '../../components/ui/Card'
import Field, { inputClass } from '../../components/ui/Field'
import PageHeader from '../../components/ui/PageHeader'
import Spinner from '../../components/ui/Spinner'
import { NOTE_MAX_LENGTH, validateNote } from '../../utils/noteValidation'
import {
  addGuidanceNote,
  deleteGuidanceNote,
  getCounsellorOverview,
  getCounsellorStudent,
  reviewRoadmap,
  reviewRoadmapTask,
  updateGuidanceNote,
} from '../../api/counsellor'

function StatCard({ label, value, icon: Icon }) {
  return (
    <Card className="flex items-center justify-between gap-4">
      <div>
        <p className="text-xs font-bold uppercase tracking-wider text-slate-400">{label}</p>
        <p className="mt-1 text-2xl font-bold text-slate-900">{value ?? '—'}</p>
      </div>
      <span className="grid h-10 w-10 place-items-center rounded-xl bg-mint-50 text-mint-700"><Icon size={19} /></span>
    </Card>
  )
}

export default function CounsellorDashboard() {
  const [overview, setOverview] = useState(null)
  const [students, setStudents] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [detail, setDetail] = useState(null)
  const [note, setNote] = useState('')
  const [newNoteError, setNewNoteError] = useState('')
  const [savingNewNote, setSavingNewNote] = useState(false)
  const [reviewDrafts, setReviewDrafts] = useState({})
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  const [editingNote, setEditingNote] = useState(null)
  const [editDraft, setEditDraft] = useState('')
  const [editError, setEditError] = useState('')
  const [savingNote, setSavingNote] = useState(false)

  const [deleteTarget, setDeleteTarget] = useState(null)
  const [deleteError, setDeleteError] = useState('')
  const [deletingNote, setDeletingNote] = useState(false)

  const loadOverview = async () => {
    const data = await getCounsellorOverview()
    setOverview(data.overview)
    setStudents(data.students)
    if (data.students.length && !selectedId) setSelectedId(data.students[0].id)
  }

  useEffect(() => {
    loadOverview().catch((err) => setError(err.normalizedMessage))
  }, [])

  useEffect(() => {
    if (!selectedId) return
    getCounsellorStudent(selectedId)
      .then(setDetail)
      .catch((err) => setError(err.normalizedMessage))
  }, [selectedId])

  const refreshDetail = async () => {
    if (!selectedId) return null
    try {
      const data = await getCounsellorStudent(selectedId)
      setDetail(data)
      await loadOverview()
      return data
    } catch (err) {
      setError(err.normalizedMessage)
      return null
    }
  }

  const isNoteConflict = (err) => err.response?.data?.error?.code === 'note_version_conflict'

  const submitNote = async (event) => {
    event.preventDefault()
    if (savingNewNote) return
    const validationError = validateNote(note)
    setNewNoteError(validationError)
    if (validationError || !selectedId) return
    setSavingNewNote(true)
    setError('')
    setMessage('')
    try {
      const data = await addGuidanceNote(selectedId, { note: note.trim() })
      setNote('')
      setNewNoteError('')
      setMessage(data.message || 'Guidance note saved.')
      await refreshDetail()
    } catch (err) {
      setError(err.normalizedMessage)
    } finally {
      setSavingNewNote(false)
    }
  }

  const openEditNote = (item) => {
    setError('')
    setMessage('')
    setEditError('')
    setEditingNote({ id: item.id, note: item.note || '', version: item.version })
    setEditDraft(item.note || '')
  }

  const closeEditNote = () => {
    setEditingNote(null)
    setEditDraft('')
    setEditError('')
    setSavingNote(false)
  }

  const dismissEditNote = () => {
    if (!savingNote) closeEditNote()
  }

  const saveEditedNote = async (event) => {
    event.preventDefault()
    if (savingNote) return
    const validationError = validateNote(editDraft)
    setEditError(validationError)
    if (validationError || !editingNote) return
    setSavingNote(true)
    setError('')
    setMessage('')
    try {
      const data = await updateGuidanceNote(editingNote.id, {
        note: editDraft.trim(),
        expected_version: editingNote.version,
      })
      setMessage(data.message || 'Note updated.')
      closeEditNote()
      await refreshDetail()
    } catch (err) {
      if (isNoteConflict(err)) {
        const latestDetail = await refreshDetail()
        const latest = latestDetail?.guidance_notes?.find((item) => item.id === editingNote.id)
        if (latest) {
          setEditingNote({ id: latest.id, note: latest.note || '', version: latest.version })
          setEditDraft(latest.note || '')
          setEditError('This note changed since you opened it. The latest text has been loaded; review it and save again.')
        } else {
          closeEditNote()
          setMessage('That note no longer exists.')
        }
      } else {
        setEditError(err.normalizedMessage)
      }
    } finally {
      setSavingNote(false)
    }
  }

  const openDeleteNote = (item) => {
    setError('')
    setMessage('')
    setDeleteError('')
    setDeleteTarget(item)
  }

  const closeDeleteNote = () => {
    setDeleteTarget(null)
    setDeleteError('')
    setDeletingNote(false)
  }

  const dismissDeleteNote = () => {
    if (!deletingNote) closeDeleteNote()
  }

  const confirmDeleteNote = async () => {
    if (!deleteTarget || deletingNote) return
    setDeletingNote(true)
    setDeleteError('')
    try {
      const data = await deleteGuidanceNote(deleteTarget.id, deleteTarget.version)
      setMessage(data.message || 'Note deleted.')
      closeDeleteNote()
      await refreshDetail()
    } catch (err) {
      if (isNoteConflict(err)) {
        const latestDetail = await refreshDetail()
        const latest = latestDetail?.guidance_notes?.find((item) => item.id === deleteTarget.id)
        if (latest) {
          setDeleteTarget(latest)
          setDeleteError('This note changed since you opened it. Review the latest text and confirm again.')
        } else {
          closeDeleteNote()
          setMessage('That note no longer exists.')
        }
      } else {
        setDeleteError(err.normalizedMessage)
      }
    } finally {
      setDeletingNote(false)
    }
  }

  useEffect(() => {
    if (!editingNote && !deleteTarget) return undefined
    const handleKeyDown = (event) => {
      if (event.key !== 'Escape') return
      if (!savingNote) closeEditNote()
      if (!deletingNote) closeDeleteNote()
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [editingNote, deleteTarget, savingNote, deletingNote])

  const saveReview = async (roadmap) => {
    const draft = reviewDrafts[roadmap.id] || {}
    try {
      const data = await reviewRoadmap(roadmap.id, {
        review_note: draft.review_note ?? roadmap.review_note ?? '',
        status: draft.status ?? roadmap.status,
      })
      setMessage(data.message)
      setReviewDrafts((items) => ({ ...items, [roadmap.id]: {} }))
      await refreshDetail()
    } catch (err) {
      setError(err.normalizedMessage)
    }
  }

  return (
    <div>
      <PageHeader
        title="Counsellor workspace"
        subtitle="Review assigned students, their recommendations and roadmaps, then record practical guidance. You only see students assigned to you."
      />

      {error && <Alert type="error">{error}</Alert>}
      {message && <div className="mt-4"><Alert type="success">{message}</Alert></div>}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Assigned students" value={overview?.assigned_students} icon={Users} />
        <StatCard label="Completed profiles" value={overview?.completed_onboarding} icon={ClipboardCheck} />
        <StatCard label="Active roadmaps" value={overview?.active_roadmaps} icon={Route} />
        <StatCard label="Guidance notes" value={overview?.guidance_notes} icon={MessageSquareText} />
      </div>

      {!overview ? <div className="mt-6"><Spinner label="Loading your assignments…" /></div> : (
        <div className="mt-6 grid gap-5 lg:grid-cols-[300px_1fr]">
          <Card>
            <h2 className="text-lg font-bold text-slate-900">Assigned students</h2>
            <div className="mt-4 space-y-2">
              {students.map((student) => (
                <button
                  key={student.id}
                  type="button"
                  onClick={() => { setSelectedId(student.id); setDetail(null) }}
                  className={`w-full rounded-xl px-3 py-2 text-left text-sm ${student.id === selectedId ? 'bg-ink-50 font-semibold text-ink-700' : 'text-slate-600 hover:bg-slate-50'}`}
                >
                  {student.full_name}
                  <span className="block text-xs font-normal text-slate-400">{student.profile_completion}% complete</span>
                </button>
              ))}
              {students.length === 0 && <p className="text-sm text-slate-500">No students are assigned to you yet.</p>}
            </div>
          </Card>

          <div className="space-y-5">
            {!detail && <Card><p className="text-sm text-slate-500">Select a student to review their profile and plans.</p></Card>}
            {detail && (
              <>
                <Card>
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div>
                      <h2 className="text-xl font-bold text-slate-900">{detail.profile.full_name || detail.student.full_name}</h2>
                      <p className="text-sm text-slate-500">{detail.student.email} · {detail.profile.state || 'State not provided'}</p>
                    </div>
                    <span className="rounded-full bg-ink-50 px-3 py-1 text-xs font-semibold text-ink-700">
                      {detail.student.profile_completion}% profile complete
                    </span>
                  </div>
                  <div className="mt-4 grid gap-4 sm:grid-cols-3 text-sm">
                    <div><p className="text-xs font-bold uppercase text-slate-400">Interests</p><p className="mt-1">{detail.profile.interests?.join(', ') || '—'}</p></div>
                    <div><p className="text-xs font-bold uppercase text-slate-400">Strengths</p><p className="mt-1">{detail.profile.strengths?.join(', ') || '—'}</p></div>
                    <div><p className="text-xs font-bold uppercase text-slate-400">Class 10</p><p className="mt-1">{detail.profile.tenth_percentage ?? '—'}%</p></div>
                  </div>
                </Card>

                <div className="grid gap-5 lg:grid-cols-2">
                  <Card>
                    <h2 className="text-base font-bold text-slate-900">Recommendations</h2>
                    <div className="mt-3 space-y-2">
                      {detail.recommendations.slice(0, 6).map((item) => (
                        <div key={item.id} className="rounded-xl border border-slate-100 p-3 text-sm">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold text-slate-800">{item.career?.name}</span>
                            <span className="text-xs text-ink-600">{item.compatibility_score}/100</span>
                          </div>
                          <p className="mt-1 text-xs text-slate-500">{item.match_reasons?.[0] || 'No reason recorded.'}</p>
                        </div>
                      ))}
                      {detail.recommendations.length === 0 && <p className="text-sm text-slate-500">No recommendations generated yet.</p>}
                    </div>
                  </Card>

                  <Card>
                    <h2 className="text-base font-bold text-slate-900">Skill gaps</h2>
                    <div className="mt-3 space-y-2">
                      {detail.skill_gap_reports.slice(0, 6).map((item) => (
                        <div key={item.id} className="rounded-xl border border-slate-100 p-3 text-sm">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold text-slate-800">{item.career?.name}</span>
                            <span className="text-xs text-amber-600">{item.coverage_score}% coverage</span>
                          </div>
                          <p className="mt-1 text-xs text-slate-500">Priority: {item.missing_skills?.slice(0, 3).map((skill) => skill.name).join(', ') || 'None'}</p>
                        </div>
                      ))}
                      {detail.skill_gap_reports.length === 0 && <p className="text-sm text-slate-500">No skill-gap analysis yet.</p>}
                    </div>
                  </Card>
                </div>

                <Card>
                  <h2 className="text-base font-bold text-slate-900">Roadmaps and reviews</h2>
                  <div className="mt-3 space-y-4">
                    {detail.roadmaps.map((roadmap) => {
                      const draft = reviewDrafts[roadmap.id] || {}
                      return (
                        <div key={roadmap.id} className="rounded-xl border border-slate-100 p-4">
                          <div className="flex flex-wrap items-center justify-between gap-3">
                            <p className="font-semibold text-slate-800">{roadmap.career?.name} · {roadmap.progress_percent}% complete</p>
                            <span className="text-xs text-slate-400">{roadmap.status}</span>
                          </div>
                          <textarea
                            className="mt-3 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                            rows={2}
                            placeholder="Add a review note for the student"
                            value={draft.review_note ?? roadmap.review_note ?? ''}
                            onChange={(event) => setReviewDrafts((items) => ({ ...items, [roadmap.id]: { ...draft, review_note: event.target.value } }))}
                          />
                          <div className="mt-2 flex flex-wrap items-center gap-3">
                            <select
                              className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
                              value={draft.status ?? roadmap.status}
                              onChange={(event) => setReviewDrafts((items) => ({ ...items, [roadmap.id]: { ...draft, status: event.target.value } }))}
                            >
                              {['active', 'paused', 'completed', 'archived'].map((status) => <option key={status} value={status}>{status}</option>)}
                            </select>
                            <Button variant="secondary" onClick={() => saveReview(roadmap)}>Save review</Button>
                          </div>
                          <div className="mt-4 space-y-2">
                            {roadmap.tasks.slice(0, 4).map((task) => (
                              <div key={task.id} className="rounded-lg bg-slate-50 p-3 text-xs">
                                <p className="font-semibold text-slate-700">{task.title}</p>
                                <input
                                  className="mt-2 w-full rounded-lg border border-slate-200 px-2 py-1.5 text-xs"
                                  placeholder="Counsellor note for this task"
                                  defaultValue={task.counsellor_notes || ''}
                                  onBlur={async (event) => {
                                    if (event.target.value === (task.counsellor_notes || '')) return
                                    try { await reviewRoadmapTask(roadmap.id, task.id, event.target.value); await refreshDetail() } catch (err) { setError(err.normalizedMessage) }
                                  }}
                                />
                              </div>
                            ))}
                          </div>
                        </div>
                      )
                    })}
                    {detail.roadmaps.length === 0 && <p className="text-sm text-slate-500">No roadmaps yet.</p>}
                  </div>
                </Card>

                <Card>
                  <div className="flex items-center justify-between gap-3">
                    <h2 className="text-base font-bold text-slate-900">Guidance notes</h2>
                    <span className="text-xs text-slate-400">{detail.guidance_notes.length} recorded</span>
                  </div>
                  <form className="mt-3 space-y-3" onSubmit={submitNote}>
                    <Field
                      label="New guidance note"
                      htmlFor="new-guidance-note"
                      error={newNoteError}
                      hint={`${note.length}/${NOTE_MAX_LENGTH} characters`}
                    >
                      <textarea
                        id="new-guidance-note"
                        className={`${inputClass} resize-y`}
                        rows={2}
                        maxLength={NOTE_MAX_LENGTH}
                        placeholder="Write a note for this student"
                        value={note}
                        onChange={(event) => {
                          setNote(event.target.value)
                          if (newNoteError) setNewNoteError('')
                        }}
                        aria-invalid={Boolean(newNoteError)}
                      />
                    </Field>
                    <Button type="submit" variant="secondary" disabled={savingNewNote || !selectedId}>
                      {savingNewNote ? 'Saving…' : 'Save note'}
                    </Button>
                  </form>
                  <div className="mt-4 space-y-2">
                    {detail.guidance_notes.map((item) => (
                      <div key={item.id} className="rounded-xl border border-slate-100 p-3 text-sm">
                        <p className="text-slate-700">{item.note}</p>
                        <p className="mt-1 text-xs text-slate-400">{item.counsellor_name} · {item.created_at ? new Date(item.created_at).toLocaleString() : ''}</p>
                        <div className="mt-2 flex gap-2">
                          <Button variant="ghost" className="px-2 py-1 text-xs" onClick={() => openEditNote(item)}>Edit</Button>
                          <Button variant="ghost" className="px-2 py-1 text-xs" onClick={() => openDeleteNote(item)}>Delete</Button>
                        </div>
                      </div>
                    ))}
                    {detail.guidance_notes.length === 0 && <p className="text-sm text-slate-500">No notes recorded yet.</p>}
                  </div>
                </Card>
              </>
            )}
          </div>
        </div>
      )}

      {editingNote && (
        <div
          className="fixed inset-0 z-50 grid place-items-center bg-slate-900/40 p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="edit-note-title"
          onClick={dismissEditNote}
        >
          <Card className="w-full max-w-lg" onClick={(event) => event.stopPropagation()}>
            <div className="flex items-start justify-between gap-4">
              <div>
                <h2 id="edit-note-title" className="text-lg font-bold text-slate-900">Edit guidance note</h2>
                <p className="mt-1 text-sm text-slate-500">
                  Update the note for {detail?.profile?.full_name || detail?.student?.full_name || 'this student'}.
                </p>
              </div>
              <Button variant="ghost" className="px-2 py-1" onClick={dismissEditNote} aria-label="Close dialog">
                <X size={18} />
              </Button>
            </div>
            <form className="mt-5 space-y-4" onSubmit={saveEditedNote}>
              <Field
                label="Note"
                htmlFor="edit-guidance-note"
                error={editError}
                hint={`${editDraft.length}/${NOTE_MAX_LENGTH} characters`}
              >
                <textarea
                  id="edit-guidance-note"
                  className={`${inputClass} resize-y`}
                  rows={5}
                  maxLength={NOTE_MAX_LENGTH}
                  autoFocus
                  value={editDraft}
                  onChange={(event) => {
                    setEditDraft(event.target.value)
                    if (editError) setEditError('')
                  }}
                  aria-invalid={Boolean(editError)}
                />
              </Field>
              <div className="flex justify-end gap-2">
                <Button type="button" variant="secondary" onClick={dismissEditNote}>Cancel</Button>
                <Button type="submit" disabled={savingNote}>{savingNote ? 'Saving…' : 'Save changes'}</Button>
              </div>
            </form>
          </Card>
        </div>
      )}

      {deleteTarget && (
        <div
          className="fixed inset-0 z-50 grid place-items-center bg-slate-900/40 p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-note-title"
          onClick={dismissDeleteNote}
        >
          <Card className="w-full max-w-md" onClick={(event) => event.stopPropagation()}>
            <div className="flex items-start justify-between gap-4">
              <div>
                <h2 id="delete-note-title" className="text-lg font-bold text-slate-900">Delete this note?</h2>
                <p className="mt-1 text-sm text-slate-500">This removes the guidance note and cannot be undone.</p>
              </div>
              <Button variant="ghost" className="px-2 py-1" onClick={dismissDeleteNote} aria-label="Close dialog">
                <X size={18} />
              </Button>
            </div>
            <p className="mt-4 max-h-24 overflow-hidden break-words rounded-xl bg-slate-50 p-3 text-sm text-slate-600">
              {deleteTarget.note}
            </p>
            {deleteError && <div className="mt-3"><Alert type="error">{deleteError}</Alert></div>}
            <div className="mt-6 flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={dismissDeleteNote}>Cancel</Button>
              <Button
                type="button"
                className="bg-rose-600 hover:bg-rose-700"
                onClick={confirmDeleteNote}
                disabled={deletingNote}
              >
                {deletingNote ? 'Deleting…' : 'Delete note'}
              </Button>
            </div>
          </Card>
        </div>
      )}
    </div>
  )
}
