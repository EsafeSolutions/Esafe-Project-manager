import { call, isPreview, readDB } from './api'

export interface CalendarStatus {
  configured: boolean
  connected: boolean
  email: string | null
  can_manage_settings: boolean
  redirect_uri: string
}
export interface CalendarLink {
  task: string
  subject?: string
  sync_status: 'Queued' | 'Synced' | 'Paused' | 'Error' | 'Preview'
  last_synced?: string
  last_error?: string
}
const key = 'esafe-preview-calendar-v1'
function read(): { connected: boolean; links: CalendarLink[] } {
  return JSON.parse(localStorage.getItem(key) || '{"connected":false,"links":[]}')
}
function save(value: ReturnType<typeof read>) {
  localStorage.setItem(key, JSON.stringify(value))
}
export const calendarApi = {
  async status(): Promise<CalendarStatus> {
    if (!isPreview) return call('status', {}, false, 'calendar')
    return {
      configured: true,
      connected: read().connected,
      email: read().connected ? 'personal@example.test' : null,
      can_manage_settings: false,
      redirect_uri: '',
    }
  },
  async connect(): Promise<{ url?: string }> {
    if (!isPreview) return call('connect', {}, true, 'calendar')
    save({ ...read(), connected: true })
    return {}
  },
  async disconnect(): Promise<unknown> {
    if (!isPreview) return call('disconnect', {}, true, 'calendar')
    save({ connected: false, links: [] })
  },
  async link(tasks: string[]): Promise<{ queued: number }> {
    if (!isPreview) return call('link_tasks', { tasks }, true, 'calendar')
    if (!read().connected) throw Error('Connect your personal Google Calendar first.')
    if (!tasks.length || tasks.length > 50) throw Error('Choose between 1 and 50 tasks.')
    const data = read()
    for (const name of tasks) {
      const task = readDB().tasks.find((t) => t.name === name)
      if (!task || (!task.exp_start_date && !task.exp_end_date))
        throw Error('Set task start/due dates before adding it to Google Calendar.')
    }
    for (const task of new Set(tasks)) {
      data.links = data.links.filter((l) => l.task !== task)
      data.links.push({
        task,
        sync_status: 'Preview',
        last_error: 'Preview only · no Google event was created.',
      })
    }
    save(data)
    return { queued: tasks.length }
  },
  async links(start = 0): Promise<{ links: CalendarLink[]; has_more: boolean }> {
    if (!isPreview) return call('linked_tasks', { start }, false, 'calendar')
    const all = read().links.map((l) => ({
      ...l,
      subject: readDB().tasks.find((t) => t.name === l.task)?.subject || 'Task unavailable',
    }))
    return { links: all.slice(start, start + 50), has_more: all.length > start + 50 }
  },
  async taskStatus(tasks: string[]): Promise<CalendarLink[]> {
    if (!tasks.length) return []
    if (!isPreview) return call('task_status', { tasks: JSON.stringify(tasks) }, false, 'calendar')
    return read().links.filter((l) => tasks.includes(l.task))
  },
  async unlink(task: string): Promise<unknown> {
    if (!isPreview) return call('unlink_task', { task }, true, 'calendar')
    save({ ...read(), links: read().links.filter((l) => l.task !== task) })
  },
  async sync(): Promise<unknown> {
    return isPreview ? { queued: true } : call('sync_now', {}, true, 'calendar')
  },
}
