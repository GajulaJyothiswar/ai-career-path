import api from './client'

export const getCounsellorOverview = () => api.get('/counsellor/overview').then((response) => response.data)
export const getCounsellorStudents = () => api.get('/counsellor/students').then((response) => response.data.students)
export const getCounsellorStudent = (id) => api.get(`/counsellor/students/${id}`).then((response) => response.data)
export const addGuidanceNote = (studentId, payload) =>
  api.post(`/counsellor/students/${studentId}/notes`, payload).then((response) => response.data)
export const updateGuidanceNote = (id, payload) => api.patch(`/counsellor/notes/${id}`, payload).then((response) => response.data)
export const deleteGuidanceNote = (id, expectedVersion) =>
  api.delete(`/counsellor/notes/${id}`, { data: { expected_version: expectedVersion } }).then((response) => response.data)
export const reviewRoadmap = (id, payload) => api.patch(`/counsellor/roadmaps/${id}`, payload).then((response) => response.data)
export const reviewRoadmapTask = (roadmapId, taskId, counsellorNotes) =>
  api.patch(`/counsellor/roadmaps/${roadmapId}/tasks/${taskId}`, { counsellor_notes: counsellorNotes }).then((response) => response.data)
