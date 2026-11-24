import api from './client'

export const getAdminOverview = () => api.get('/admin/overview').then((response) => response.data)
export const getAdminStudents = (params = {}) => api.get('/admin/students', { params }).then((response) => response.data)
export const getAdminStudent = (id) => api.get(`/admin/students/${id}`).then((response) => response.data)
export const setUserStatus = (id, isActive) => api.patch(`/admin/users/${id}/status`, { is_active: isActive }).then((response) => response.data)
export const getCounsellors = () => api.get('/admin/counsellors').then((response) => response.data.counsellors)
export const createCounsellor = (payload) => api.post('/admin/counsellors', payload).then((response) => response.data)
export const assignCounsellor = (payload) => api.post('/admin/assignments', payload).then((response) => response.data)
export const removeAssignment = (id) => api.delete(`/admin/assignments/${id}`).then((response) => response.data)
export const getAdminCareers = () => api.get('/admin/careers').then((response) => response.data.careers)
export const updateAdminCareer = (id, payload) => api.patch(`/admin/careers/${id}`, payload).then((response) => response.data)
export const getAdminActivity = (params = {}) => api.get('/admin/activity', { params }).then((response) => response.data)

// Catalogue management
export const getCatalogueOptions = () => api.get('/admin/catalogue/options').then((response) => response.data)
export const createAdminCareer = (payload) => api.post('/admin/careers', payload).then((response) => response.data)
export const deleteAdminCareer = (id) => api.delete(`/admin/careers/${id}`).then((response) => response.data)
export const updateCareerEligibility = (id, payload) => api.patch(`/admin/careers/${id}/eligibility`, payload).then((response) => response.data)
export const getRequiredSkills = (careerId) => api.get(`/admin/careers/${careerId}/required-skills`).then((response) => response.data.required_skills)
export const saveRequiredSkills = (careerId, requiredSkills) => api.put(`/admin/careers/${careerId}/required-skills`, { required_skills: requiredSkills }).then((response) => response.data)

export const getAdminPathways = () => api.get('/admin/pathways').then((response) => response.data.pathways)
export const createAdminPathway = (payload) => api.post('/admin/pathways', payload).then((response) => response.data)
export const updateAdminPathway = (id, payload) => api.patch(`/admin/pathways/${id}`, payload).then((response) => response.data)
export const deleteAdminPathway = (id) => api.delete(`/admin/pathways/${id}`).then((response) => response.data)

export const getAdminCourses = () => api.get('/admin/courses').then((response) => response.data.courses)
export const createAdminCourse = (payload) => api.post('/admin/courses', payload).then((response) => response.data)
export const updateAdminCourse = (id, payload) => api.patch(`/admin/courses/${id}`, payload).then((response) => response.data)
export const deleteAdminCourse = (id) => api.delete(`/admin/courses/${id}`).then((response) => response.data)

export const getAdminSkills = () => api.get('/admin/skills').then((response) => response.data.skills)
export const createAdminSkill = (payload) => api.post('/admin/skills', payload).then((response) => response.data)
export const updateAdminSkill = (id, payload) => api.patch(`/admin/skills/${id}`, payload).then((response) => response.data)
export const deleteAdminSkill = (id) => api.delete(`/admin/skills/${id}`).then((response) => response.data)

export const getAdminResources = () => api.get('/admin/learning-resources').then((response) => response.data.resources)
export const createAdminResource = (payload) => api.post('/admin/learning-resources', payload).then((response) => response.data)
export const updateAdminResource = (id, payload) => api.patch(`/admin/learning-resources/${id}`, payload).then((response) => response.data)
export const deleteAdminResource = (id) => api.delete(`/admin/learning-resources/${id}`).then((response) => response.data)
