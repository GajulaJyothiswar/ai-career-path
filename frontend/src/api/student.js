import api from './client'

export const getProfile = () => api.get('/student/profile').then((response) => response.data.profile)
export const getOptions = () => api.get('/student/options').then((response) => response.data)
export const getSummary = () => api.get('/student/summary').then((response) => response.data)
export const getActivity = () => api.get('/student/activity').then((response) => response.data.activity)

export const updateProfile = (payload) =>
  api.patch('/student/profile', payload).then((response) => response.data.profile)

export const submitQuestionnaire = (payload) =>
  api.post('/student/questionnaire', payload).then((response) => response.data)

export const updateInterests = (payload) => api.put('/student/interests', payload)
export const updateStrengths = (payload) => api.put('/student/strengths', payload)
export const updateSkills = (payload) => api.put('/student/skills', payload)
export const updatePreferences = (payload) => api.patch('/student/preferences', payload)

export const deleteAccount = (confirmPassword) =>
  api.delete('/student/account', { data: { confirm_password: confirmPassword } })
