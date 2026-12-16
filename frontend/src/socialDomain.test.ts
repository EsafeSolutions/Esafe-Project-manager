import { describe, expect, it } from 'vitest'
import { monthDays, postsCSV } from './socialDomain'
import { blankRecord } from './operationsTypes'

describe('social content calendar', () => {
  it('includes adjacent months and starts on Monday across a year boundary', () => {
    const days = monthDays('2026-12')
    expect(days).toHaveLength(42)
    expect(days[0]).toBe('2026-11-30')
    expect(days[41]).toBe('2027-01-10')
    expect(new Set(days).size).toBe(42)
  })
  it('includes leap day', () => {
    expect(monthDays('2028-02')).toContain('2028-02-29')
  })
})

describe('content export', () => {
  it('quotes delimiters, embedded quotes, and multiline captions', () => {
    const csv = postsCSV([{ ...blankRecord(), title: 'Launch, "ESAFE"', caption: 'First line\nSecond line' }])
    expect(csv).toContain('"Launch, ""ESAFE"""')
    expect(csv).toContain('"First line\nSecond line"')
  })
  it('neutralizes formulas including leading whitespace', () => {
    const csv = postsCSV([{ ...blankRecord(), title: '=1+1', caption: '  @SUM(A1)' }])
    expect(csv).toContain('"\'=1+1"')
    expect(csv).toContain('"\'  @SUM(A1)"')
  })
})
