import api from './client'

export const getCareers = (params = {}) =>
  api.get('/careers', { params }).then((response) => response.data)

export const getCareer = (slug) =>
  api.get(`/careers/${encodeURIComponent(slug)}`).then((response) => response.data.career)

export const getPathways = () =>
  api.get('/careers/pathways').then((response) => response.data.pathways)
