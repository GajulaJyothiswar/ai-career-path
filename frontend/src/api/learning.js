import api from './client'

export const generateSkillGap = (career) =>
  api.post('/skill-gap/generate', career).then((response) => response.data)

export const getSkillGapReports = () =>
  api.get('/skill-gap').then((response) => response.data.reports)

export const generateRoadmap = (career) =>
  api.post('/roadmaps/generate', career).then((response) => response.data)

export const getRoadmaps = () =>
  api.get('/roadmaps').then((response) => response.data.roadmaps)

export const updateRoadmapStatus = (id, status) =>
  api.patch(`/roadmaps/${id}`, { status }).then((response) => response.data.roadmap)

export const updateRoadmapTask = (roadmapId, taskId, status) =>
  api.patch(`/roadmaps/${roadmapId}/tasks/${taskId}`, { status }).then((response) => response.data)
