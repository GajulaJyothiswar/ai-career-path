// Pure helpers for Phase 5 guidance explanations. Kept separate from React so
// they can be tested without rendering a page.

export const COMPONENT_LABELS = {
  interests: 'Interests',
  strengths: 'Strengths',
  skills: 'Existing skills',
  academic_alignment: 'Class 10 result',
  learning_preference: 'Learning preference',
  state_applicability: 'State applicability',
  academic_context: 'Optional context',
}

export const GUIDANCE_GAP_LABELS = {
  preferred_subjects: 'favourite subjects',
  preferred_stream: 'intended stream',
  career_goals: 'career goals',
  interests: 'interests',
  strengths: 'strengths',
  skills: 'existing skills',
}

export const TASK_KIND_LABELS = {
  milestone: 'Milestone',
  practice: 'Practice',
  project: 'Project',
  resource: 'Resource',
  review: 'Review',
}

export function formatScoreBreakdown(record) {
  const breakdown = record?.score_breakdown
  const components = breakdown?.rule_components
  if (!components || typeof components !== 'object') return []
  return Object.entries(components).map(([key, value]) => ({
    key,
    label: COMPONENT_LABELS[key] || key.replace(/_/g, ' '),
    value: Number(value) || 0,
  }))
}

export function explanationSummary(record) {
  const inputs = record?.explanation_inputs
  if (!inputs) return null
  const used = Array.isArray(inputs.used) ? inputs.used : []
  const missing = Array.isArray(inputs.missing) ? inputs.missing : []
  return {
    sufficiency: inputs.data_sufficiency || 'unknown',
    used,
    missing,
    note: inputs.note || '',
  }
}

export function guidanceGapText(fields) {
  if (!Array.isArray(fields) || fields.length === 0) return ''
  const labels = fields.map((field) => GUIDANCE_GAP_LABELS[field] || field)
  if (labels.length === 1) return `Add ${labels[0]} for a more specific explanation.`
  return `Add ${labels.slice(0, -1).join(', ')} and ${labels[labels.length - 1]} for a more specific explanation.`
}

export function taskKindLabel(kind) {
  return TASK_KIND_LABELS[kind] || 'Practice'
}
