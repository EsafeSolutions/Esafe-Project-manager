import { beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
const storage = new Map<string, string>()
let calendar: typeof import('./calendarApi').calendarApi
let core: typeof import('./api')
beforeAll(async () => {
  vi.stubGlobal('window', {})
  vi.stubGlobal('localStorage', {
    getItem: (key: string) => storage.get(key) || null,
    setItem: (key: string, value: string) => storage.set(key, value),
  })
  core = await import('./api')
  calendar = (await import('./calendarApi')).calendarApi
})
beforeEach(() => {
  storage.clear()
  core.saveDB(core.readDB())
})
describe('personal calendar preview', () => {
  it('requires an opt-in connection and persists task-specific links without duplicates', async () => {
    const task = core.readDB().tasks[0]!
    await expect(calendar.link([task.name])).rejects.toThrow('Connect')
    await calendar.connect()
    await calendar.link([task.name, task.name])
    await calendar.link([task.name])
    const links = await calendar.links()
    expect(links.links).toHaveLength(1)
    expect(links.links[0]!.subject).toBe(task.subject)
    expect(links.links[0]!.sync_status).toBe('Preview')
    expect(await calendar.taskStatus(['another-task'])).toEqual([])
  })
  it('rejects a mixed batch with an undated task before storing any links', async () => {
    await calendar.connect()
    const db = core.readDB(),
      task = { ...db.tasks[0]!, name: 'NO-DATE', exp_start_date: null, exp_end_date: null }
    db.tasks.push(task)
    core.saveDB(db)
    await expect(calendar.link([db.tasks[0]!.name, task.name])).rejects.toThrow('dates')
    expect((await calendar.links()).links).toEqual([])
  })
  it('unlinks only the calendar event and disconnects without modifying tasks', async () => {
    await calendar.connect()
    const tasks = core.readDB().tasks,
      before = JSON.stringify(tasks)
    await calendar.link(tasks.slice(0, 2).map((t) => t.name))
    await calendar.unlink(tasks[0]!.name)
    expect((await calendar.links()).links.map((l) => l.task)).toEqual([tasks[1]!.name])
    await calendar.disconnect()
    expect((await calendar.status()).connected).toBe(false)
    expect((await calendar.links()).links).toEqual([])
    expect(JSON.stringify(core.readDB().tasks)).toBe(before)
  })
})
