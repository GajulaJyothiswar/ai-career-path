import { describe, expect, it } from 'vitest'
import {
  explanationSummary,
  formatScoreBreakdown,
  guidanceGapText,
  taskKindLabel,
} from '../guidance'

describe('Phase 5 guidance helpers', () => {
  it('formats stored rule components with readable labels', () => {
    const rows = formatScoreBreakdown({
      score_breakdown: {
        rule_components: { interests: 30, academic_alignment: 15, academic_context: 2 },
      },
    })
    expect(rows).toEqual([
      { key: 'interests', label: 'Interests', value: 30 },
      { key: 'academic_alignment', label: 'Class 10 result', value: 15 },
      { key: 'academic_context', label: 'Optional context', value: 2 },
    ])
  })

  it('returns no breakdown for older recommendation rows', () => {
    expect(formatScoreBreakdown({})).toEqual([])
    expect(formatScoreBreakdown({ score_breakdown: null })).toEqual([])
  })

  it('summarises explanation inputs without inventing fields', () => {
    expect(explanationSummary({
      explanation_inputs: {
        data_sufficiency: 'limited',
        used: ['Class 10 percentage'],
        missing: ['Interests'],
        note: 'Missing fields are never guessed.',
      },
    })).toEqual({
      sufficiency: 'limited',
      used: ['Class 10 percentage'],
      missing: ['Interests'],
      note: 'Missing fields are never guessed.',
    })
    expect(explanationSummary({})).toBeNull()
  })

  it('turns guidance gaps into optional, non-blocking prompts', () => {
    expect(guidanceGapText(['preferred_stream'])).toBe(
      'Add intended stream for a more specific explanation.',
    )
    expect(guidanceGapText(['preferred_subjects', 'career_goals'])).toBe(
      'Add favourite subjects and career goals for a more specific explanation.',
    )
    expect(guidanceGapText([])).toBe('')
  })

  it('labels roadmap task kinds with a safe default', () => {
    expect(taskKindLabel('milestone')).toBe('Milestone')
    expect(taskKindLabel('project')).toBe('Project')
    expect(taskKindLabel(null)).toBe('Practice')
  })
})
