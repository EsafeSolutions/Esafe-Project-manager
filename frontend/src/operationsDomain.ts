import type { OpRecord, Item } from './operationsTypes'
export function capacity(resource: OpRecord, day: string): number {
  if (!resource.enabled) return 0
  const override = resource.exceptions.find((x) => x.day === day)
  if (override) return Number(override.hours)
  const weekday = (new Date(day + 'T12:00:00Z').getUTCDay() + 6) % 7
  return resource.working_days.split(',').map(Number).includes(weekday)
    ? Number(resource.daily_hours)
    : 0
}
export function workload(allocations: OpRecord[], appointments: OpRecord[]): number {
  const planned = new Map<string, number>(),
    booked = new Map<string, number>()
  let extra = 0
  for (const a of allocations.filter((a) => a.status !== 'Cancelled'))
    planned.set(a.task, (planned.get(a.task) || 0) + Number(a.hours))
  for (const a of appointments.filter((a) => a.status !== 'Cancelled')) {
    const duration =
      (Date.parse(a.end_utc.replace(' ', 'T') + 'Z') -
        Date.parse(a.start_utc.replace(' ', 'T') + 'Z')) /
      3600000
    if (a.task) booked.set(a.task, (booked.get(a.task) || 0) + duration)
    else extra += duration
  }
  return (
    extra +
    [...new Set([...planned.keys(), ...booked.keys()])].reduce(
      (n, k) => n + Math.max(planned.get(k) || 0, booked.get(k) || 0),
      0,
    )
  )
}
export function localUTC(local: string, zone: string): string {
  const target = Date.parse(local + 'Z')
  if (!Number.isFinite(target)) throw Error('Choose a valid local time.')
  const fmt = new Intl.DateTimeFormat('sv-SE', {
    timeZone: zone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  })
  const matches: number[] = []
  // Offset candidates cover half/quarter-hour zones as well as DST transitions.
  for (let offset = -14 * 60; offset <= 14 * 60; offset += 15) {
    const utc = target + offset * 60000
    if (fmt.format(utc).replace(' ', 'T') === local) matches.push(utc)
  }
  if (matches.length !== 1)
    throw Error(
      'This local time is ambiguous or does not exist due to a clock change. Choose another time.',
    )
  return new Date(matches[0]!).toISOString().slice(0, 19)
}
export function validateItems(items: Item[], complete = false, evidence: string[] = []) {
  if (!items.length || items.length > 100) throw Error('A checklist needs between 1 and 100 items.')
  if (new Set(items.map((x) => x.item_key)).size !== items.length)
    throw Error('Checklist item identities must be unique.')
  for (const i of items) {
    if (!i.label.trim()) throw Error('Every item needs a label.')
    if (complete) {
      if (i.required && i.result === 'Pending') throw Error('Finish every required checklist item.')
      if (i.result === 'Fail' && !i.notes.trim())
        throw Error('Describe each failed item in its notes.')
      if (i.photo_required && i.result !== 'N/A' && !evidence.includes(i.item_key))
        throw Error('Upload required photo evidence, or mark the item N/A.')
    }
  }
  if (evidence.some((key) => !items.some((i) => i.item_key === key)))
    throw Error('Items with photo evidence cannot be removed.')
}
export function httpsURL(value: string, drive = false) {
  if (!value) return ''
  let u: URL
  try {
    u = new URL(value)
  } catch {
    throw Error('Use a valid HTTPS link.')
  }
  if (u.protocol !== 'https:' || u.username || u.password) throw Error('Use a valid HTTPS link.')
  if (
    drive &&
    (u.hostname !== 'drive.google.com' || !/^\/drive\/(?:u\/\d+\/)?folders\//.test(u.pathname))
  )
    throw Error('Use a Google Drive folder link.')
  return value
}
export function videoEmbed(value: string): string {
  try {
    const u = new URL(httpsURL(value))
    let id = ''
    if (u.hostname === 'youtu.be') id = u.pathname.slice(1)
    else if (['www.youtube.com', 'youtube.com'].includes(u.hostname))
      id = u.searchParams.get('v') || u.pathname.split('/').pop() || ''
    if (/^[\w-]{11}$/.test(id)) return 'https://www.youtube-nocookie.com/embed/' + id
    if (['vimeo.com', 'www.vimeo.com'].includes(u.hostname) && /^\/\d+$/.test(u.pathname))
      return 'https://player.vimeo.com/video' + u.pathname
  } catch {
    /* a regular external link */
  }
  return ''
}
