import api from './client'

// Global admin institution registration and verification
export const getInstitutions = (params = {}) =>
  api.get('/admin/institutions', { params }).then((response) => response.data)
export const getInstitution = (id) =>
  api.get(`/admin/institutions/${id}`).then((response) => response.data)
export const registerInstitution = (payload) =>
  api.post('/admin/institutions', payload).then((response) => response.data)
export const reviewInstitution = (id, payload) =>
  api.patch(`/admin/institutions/${id}/verification`, payload).then((response) => response.data)
export const addInstitutionAdmin = (id, email) =>
  api.post(`/admin/institutions/${id}/admins`, { email }).then((response) => response.data)

// Institution administrator workspace
export const getInstitutionProfile = () =>
  api.get('/admin/institution/profile').then((response) => response.data.institution)
export const getInstitutionMembers = (params = {}) =>
  api.get('/admin/institution/members', { params }).then((response) => response.data.members)
export const updateInstitutionMember = (id, status) =>
  api.patch(`/admin/institution/members/${id}`, { status }).then((response) => response.data)
export const getInstitutionSummary = () =>
  api.get('/admin/institution/summary').then((response) => response.data.summary)
export const getInstitutionActivity = (params = {}) =>
  api.get('/admin/institution/activity', { params }).then((response) => response.data)

// Invitations
export const createInvitation = (payload) =>
  api.post('/admin/institution/invitations', payload).then((response) => response.data.invitation)
export const listInvitations = () =>
  api.get('/admin/institution/invitations').then((response) => response.data.invitations)
export const revokeInvitation = (id) =>
  api.post(`/admin/institution/invitations/${id}/revoke`).then((response) => response.data)
export const previewInvitation = (code) =>
  api.get(`/invitations/${code}`).then((response) => response.data.invitation)
export const acceptInvitation = (code, payload = {}) =>
  api.post(`/invitations/${code}/accept`, payload).then((response) => response.data)
export const registerWithInvitation = (code, payload) =>
  api.post(`/invitations/${code}/register`, payload).then((response) => response.data)

// Student consent and privacy requests
export const getMyConsents = () =>
  api.get('/me/consents').then((response) => response.data.consents)
export const grantSchoolConsent = (payload) =>
  api.post('/me/consents/school', payload).then((response) => response.data)
export const withdrawSchoolConsent = (id) =>
  api.post(`/me/consents/${id}/withdraw`).then((response) => response.data)
export const getMyPrivacyRequests = () =>
  api.get('/me/privacy-requests').then((response) => response.data.privacy_requests)
export const createPrivacyRequest = (payload) =>
  api.post('/me/privacy-requests', payload).then((response) => response.data)
export const getInstitutionPrivacyRequests = () =>
  api.get('/admin/institution/privacy-requests').then((response) => response.data.privacy_requests)
export const reviewPrivacyRequest = (id, payload) =>
  api.patch(`/admin/institution/privacy-requests/${id}`, payload).then((response) => response.data)
