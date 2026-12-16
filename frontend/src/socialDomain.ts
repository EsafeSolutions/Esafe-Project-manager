import type { OpRecord } from './operationsTypes'

export const socialPlatforms = ['Instagram', 'Facebook', 'LinkedIn', 'TikTok', 'YouTube', 'X', 'Google Business']
export const socialStatuses = ['Draft', 'Ready', 'Scheduled', 'Published']

export function monthDays(month: string): string[] {
  const first = new Date(month + '-01T12:00:00Z')
  const start = new Date(first)
  start.setUTCDate(1 - (first.getUTCDay() + 6) % 7)
  return Array.from({ length: 42 }, (_, i) => {
    const day = new Date(start)
    day.setUTCDate(start.getUTCDate() + i)
    return day.toISOString().slice(0, 10)
  })
}

export function postsCSV(posts: OpRecord[]): string {
  const cell = (value: string) => {
    // Prevent spreadsheet formulas in user-authored captions and titles.
    const safe = /^[\s]*[=+@-]/.test(value) ? "'" + value : value
    return '"' + safe.replaceAll('"', '""') + '"'
  }
  return '\uFEFF' + [
    ['Title', 'Platform', 'Status', 'Planned time (UTC)', 'Project', 'Caption', 'Asset URL', 'Published URL'],
    ...posts.map(p => [p.title, p.platform, p.status, p.publish_at, p.project, p.caption, p.asset_url, p.published_url]),
  ].map(row => row.map(cell).join(',')).join('\r\n')
}
