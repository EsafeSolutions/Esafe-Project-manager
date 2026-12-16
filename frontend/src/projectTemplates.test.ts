import { describe, expect, it } from 'vitest'
import { projectTemplates } from './projectTemplates'
import { templatePlan, validatePlan } from './domain'

describe('default project templates', () => {
  it('provides six distinct categories', () => {
    expect(projectTemplates).toHaveLength(6)
    expect(new Set(projectTemplates.map((t) => t.id)).size).toBe(6)
  })
  for (const template of projectTemplates) {
    it(`builds a valid editable ${template.title} plan across the year boundary`, () => {
      const plan = templatePlan(template.title, '2026-12-28', template.id)
      expect(validatePlan(plan)).toBeNull()
      expect(plan.tasks).toHaveLength(8)
      expect(plan.tasks[0]!.title).toBe(template.tasks[0]!.title)
      expect(plan.tasks[7]!.due_date).toBe('2027-01-12')
    })
  }
  it('rejects unknown templates', () => {
    expect(() => templatePlan('Example project', '2026-12-28', 'missing')).toThrow('Unknown project template')
  })
})
