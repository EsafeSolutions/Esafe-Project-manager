import { describe, expect, it } from 'vitest'
import { templatePlan, validatePlan } from './domain'
describe('plan review validation', () => {
  it('handles year boundaries and clearly identifies template output', () => {
    const plan = templatePlan('Install a CCTV system', '2026-12-28')
    expect(plan.tasks[5]!.due_date).toBe('2027-01-08')
    expect(plan.assumptions[0]).toContain('not AI generated')
    expect(validatePlan(plan)).toBeNull()
  })
  it('blocks a circular dependency introduced in the editable preview', () => {
    const plan = templatePlan('Install a CCTV system', '2026-12-10')
    plan.tasks[0]!.depends_on = ['t6']
    expect(validatePlan(plan)).toContain('cycle')
  })
  it('blocks impossible calendar dates rather than normalizing them', () => {
    const plan = templatePlan('Install a CCTV system', '2026-12-10')
    plan.tasks[0]!.due_date = '2026-02-30'
    expect(validatePlan(plan)).toContain('dates')
  })
  it('blocks a task starting before its prerequisite is finished', () => {
    const plan = templatePlan('Install a CCTV system', '2026-12-10')
    plan.tasks[1]!.start_date = '2026-12-10'
    expect(validatePlan(plan)).toContain('prerequisite')
  })
  it('blocks invalid effort after inline edits', () => {
    const plan = templatePlan('Install a CCTV system', '2026-12-10')
    plan.tasks[0]!.hours = NaN
    expect(validatePlan(plan)).toContain('Effort')
  })
})
