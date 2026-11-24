export const INVITATION_ROLES = ['student', 'counsellor']
export const PRIVACY_REQUEST_TYPES = ['access', 'correction', 'withdraw_consent', 'delete']

export function normaliseInvitationRole(value) {
  const role = String(value || '').trim().toLowerCase()
  return INVITATION_ROLES.includes(role) ? role : null
}

export function maskEmail(email) {
  const value = String(email || '')
  const at = value.indexOf('@')
  if (at < 1) return '***'
  return `${value.slice(0, Math.min(2, at))}***${value.slice(at)}`
}

export function isInvitationActive(invitation) {
  if (!invitation || invitation.status !== 'active') return false
  if (!invitation.expires_at) return false
  return new Date(invitation.expires_at).getTime() > Date.now()
}

export function buildSchoolConsentPayload(institutionId, form) {
  const id = Number(institutionId)
  if (!Number.isInteger(id) || id <= 0) {
    throw new Error('Choose an active school before granting consent.')
  }
  return {
    institution_id: id,
    school_participation: Boolean(form.school_participation),
    data_sharing: Boolean(form.data_sharing),
    counsellor_access: Boolean(form.counsellor_access),
    guardian_required: Boolean(form.guardian_required),
    guardian_consent: Boolean(form.guardian_consent),
    guardian_name: form.guardian_name?.trim() || undefined,
    guardian_relationship: form.guardian_relationship?.trim() || undefined,
    guardian_email: form.guardian_email?.trim() || undefined,
  }
}

export function privacyRequestLabel(type) {
  return String(type || '')
    .replaceAll('_', ' ')
    .replace(/^\w/, (letter) => letter.toUpperCase())
}
