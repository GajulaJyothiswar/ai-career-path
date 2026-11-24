import { describe, expect, it } from 'vitest'
import {
  buildSchoolConsentPayload,
  isInvitationActive,
  maskEmail,
  normaliseInvitationRole,
  privacyRequestLabel,
} from '../onboarding'

describe('school onboarding helpers', () => {
  it('accepts only student and counsellor invitation roles', () => {
    expect(normaliseInvitationRole(' Student ')).toBe('student')
    expect(normaliseInvitationRole('counsellor')).toBe('counsellor')
    expect(normaliseInvitationRole('institution_admin')).toBeNull()
  })

  it('masks invited email addresses without revealing the full address', () => {
    expect(maskEmail('student@example.com')).toBe('st***@example.com')
    expect(maskEmail('invalid')).toBe('***')
  })

  it('treats expired and consumed invitations as inactive', () => {
    const future = new Date(Date.now() + 60_000).toISOString()
    const past = new Date(Date.now() - 60_000).toISOString()
    expect(isInvitationActive({ status: 'active', expires_at: future })).toBe(true)
    expect(isInvitationActive({ status: 'active', expires_at: past })).toBe(false)
    expect(isInvitationActive({ status: 'consumed', expires_at: future })).toBe(false)
  })

  it('builds a consent payload with an integer institution id and explicit flags', () => {
    const payload = buildSchoolConsentPayload('7', {
      school_participation: true,
      data_sharing: true,
      counsellor_access: false,
      guardian_required: false,
      guardian_consent: false,
      guardian_name: '  ',
      guardian_email: '',
    })
    expect(payload).toMatchObject({
      institution_id: 7,
      school_participation: true,
      data_sharing: true,
      counsellor_access: false,
    })
    expect(payload.guardian_name).toBeUndefined()
    expect(() => buildSchoolConsentPayload('', {})).toThrow(/active school/)
  })

  it('formats privacy request labels for display', () => {
    expect(privacyRequestLabel('withdraw_consent')).toBe('Withdraw consent')
    expect(privacyRequestLabel('access')).toBe('Access')
  })
})
