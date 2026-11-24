import api from './client'

export const getModelStatus = () =>
  api.get('/recommendations/model-status').then((response) => response.data)

export const generateRecommendations = (limit = 6) =>
  api.post('/recommendations/generate', null, { params: { limit } }).then((response) => response.data)

export const getRecommendations = () =>
  api.get('/recommendations').then((response) => response.data.recommendations)

export const toggleRecommendationSaved = (id, isSaved) =>
  api.patch(`/recommendations/${id}/save`, { is_saved: isSaved }).then((response) => response.data.recommendation)

export const submitRecommendationFeedback = (id, payload) =>
  api.post(`/recommendations/${id}/feedback`, payload).then((response) => response.data)
