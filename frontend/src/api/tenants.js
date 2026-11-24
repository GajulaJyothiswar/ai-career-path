import api from './client'

export const getTenants = () => api.get('/tenants').then((response) => response.data)
export const getActiveTenant = () => api.get('/tenants/active').then((response) => response.data)
export const setActiveTenant = (institutionId) =>
  api.post('/tenants/active', { institution_id: institutionId }).then((response) => response.data)
export const leaveSchool = () => api.post('/tenants/leave').then((response) => response.data)
export const transferStudent = (studentUserId, institutionId) =>
  api
    .post(`/tenants/students/${studentUserId}/transfer`, { institution_id: institutionId })
    .then((response) => response.data)
