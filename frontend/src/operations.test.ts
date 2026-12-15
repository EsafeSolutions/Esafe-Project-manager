import { beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { blankRecord, newItem, newCard } from './operationsTypes'
import { capacity, localUTC, workload, httpsURL, videoEmbed } from './operationsDomain'
import { cellValue } from './sheet'
const storage = new Map<string, string>()
let operations: typeof import('./operationsApi').operations
let core: typeof import('./api')
beforeAll(async () => {
  vi.stubGlobal('window', {})
  vi.stubGlobal('localStorage', {
    getItem: (k: string) => storage.get(k) || null,
    setItem: (k: string, v: string) => storage.set(k, v),
  })
  core = await import('./api')
  core.session.boot = await core.api.bootstrap()
  operations = (await import('./operationsApi')).operations
})
beforeEach(() => storage.clear())
describe('operations workflows', () => {
  it('lists existing tasks beyond my ownership with filters and pagination', async () => {
    const mine = await core.api.listTasks({ scope: 'mine', include_completed: 1 })
    const all = await core.api.listTasks({ scope: 'all', include_completed: 1 })
    expect(all.tasks.length).toBeGreaterThan(mine.tasks.length)
    const first = await core.api.listTasks({ scope: 'all', include_completed: 1, page_length: 2 })
    const next = await core.api.listTasks({
      scope: 'all',
      include_completed: 1,
      page_length: 2,
      start: 2,
    })
    expect(first.has_more).toBe(true)
    expect(next.tasks.some((t) => first.tasks.some((a) => a.name === t.name))).toBe(false)
    const project = core.readDB().projects[0]!.name
    expect(
      (await core.api.listTasks({ scope: 'all', project, include_completed: 1 })).tasks.every(
        (t) => t.project === project,
      ),
    ).toBe(true)
  })
  it('finds legacy standalone tasks without requiring a project link', async () => {
    const db = core.readDB()
    db.tasks.push({
      ...db.tasks[0]!,
      name: 'STANDALONE-TEST',
      subject: 'Standalone review',
      project: '',
      esafe_owner: null,
      status: 'Open',
    })
    core.saveDB(db)
    const found = await core.api.listTasks({ scope: 'all', search: 'Standalone review' })
    expect(found.tasks).toHaveLength(1)
    expect(found.tasks[0]!.project).toBe('')
  })
  it('seeds valid task parents after a new CRM project was added first', async () => {
    await core.api.createProject({
      project_name: 'New handover without tasks',
      company: 'ESAFE Demo',
      customer: null,
      notes: '',
      expected_start_date: null,
      expected_end_date: null,
    })
    const allocations = await operations.list('allocation'),
      db = core.readDB()
    expect(
      allocations.every((a) => db.tasks.find((t) => t.name === a.task)?.project === a.project),
    ).toBe(true)
  })
  it('finds a project board from task tags without making it a task-only board', async () => {
    const board = (await operations.list('board'))[0]!,
      tag = board.canvas.cards[0]!.task
    expect(board.task).toBe('')
    expect((await operations.list('board', { task: tag })).map((b) => b.name)).toContain(board.name)
  })
  it('can edit a task after its Drive folder link was saved', async () => {
    const t = core.readDB().tasks[2]!,
      d = await operations.drive('Task', t.name)
    await operations.saveDrive(
      'Task',
      t.name,
      'https://drive.google.com/drive/folders/example',
      d.modified,
    )
    const revision = await operations.drive('Task', t.name),
      { name, modified, project, ...input } = t
    await expect(
      core.api.saveTask(
        project,
        { ...input, description: 'Updated scope' },
        { ...t, modified: revision.modified },
      ),
    ).resolves.toMatchObject({ description: 'Updated scope' })
  })
  it('handles calendars and DST safely', () => {
    expect(capacity(blankRecord(), '2026-12-12')).toBe(0)
    expect(localUTC('2026-12-11T09:00', 'Asia/Colombo')).toBe('2026-12-11T03:30:00')
    expect(() => localUTC('2026-11-01T01:30', 'America/New_York')).toThrow('ambiguous')
    expect(() => localUTC('2026-03-08T02:30', 'America/New_York')).toThrow('ambiguous')
  })
  it('prevents overlapping appointments but allows adjacent times and cancellation', async () => {
    const r = (await operations.list('resource'))[0]!,
      p = core.readDB().projects[0]!,
      base = {
        ...blankRecord(),
        project: p.name,
        resource: r.name,
        title: 'Site review',
        start_local: '2026-12-14T09:00',
        end_local: '2026-12-14T10:00',
        status: 'Scheduled',
      }
    const a = await operations.save('appointment', base)
    await expect(operations.save('appointment', { ...base, title: 'Clash' })).rejects.toThrow(
      'already has',
    )
    await operations.save('appointment', {
      ...base,
      start_local: '2026-12-14T10:00',
      end_local: '2026-12-14T11:00',
    })
    await operations.save('appointment', { ...a, status: 'Cancelled' })
    await operations.save('appointment', base)
    expect(await operations.list('appointment')).toHaveLength(3)
  })
  it('rejects cross-project task links and duplicate allocations', async () => {
    const r = (await operations.list('resource'))[0]!,
      db = core.readDB(),
      p = db.projects[0]!,
      t = db.tasks.find((t) => t.project === p.name)!
    const value = {
      ...blankRecord(),
      project: p.name,
      task: t.name,
      resource: r.name,
      allocation_date: '2026-12-14',
      hours: 6,
      status: 'Planned',
    }
    await operations.save('allocation', value)
    await expect(operations.save('allocation', value)).rejects.toThrow('existing allocation')
    await expect(
      operations.save('allocation', {
        ...value,
        task: db.tasks.find((t) => t.project !== p.name)!.name,
      }),
    ).rejects.toThrow('belong')
  })
  it('keeps saved versions and rejects stale board updates', async () => {
    const b = (await operations.list('board'))[0]!,
      copy = structuredClone(b)
    b.title = 'Updated plan'
    await operations.save('board', b)
    await expect(operations.save('board', copy)).rejects.toThrow('changed')
  })
  it('requires checklist results, failure notes and photo evidence', async () => {
    const c = (await operations.list('checklist'))[0]!
    await expect(operations.save('checklist', { ...c, status: 'Completed' })).rejects.toThrow(
      'required',
    )
    c.items.forEach((i) => (i.result = 'Pass'))
    await expect(operations.save('checklist', { ...c, status: 'Completed' })).rejects.toThrow(
      'photo',
    )
    c.items[0]!.result = 'N/A'
    const done = await operations.save('checklist', { ...c, status: 'Completed' })
    await expect(operations.save('checklist', { ...done, title: 'tamper' })).rejects.toThrow(
      'Reopen',
    )
    const reopened = await operations.save('checklist', {
      ...done,
      status: 'In progress',
      reopen_reason: 'Review findings',
    })
    expect(reopened.status).toBe('In progress')
  })
  it('preserves full resource workload when project cards are filtered', async () => {
    const b = blankRecord()
    expect(
      workload(
        [{ ...b, task: 'T', hours: 4, status: 'Planned' }],
        [
          {
            ...b,
            task: 'T',
            start_utc: '2026-12-11T09:00:00',
            end_utc: '2026-12-11T11:00:00',
            status: 'Scheduled',
          },
        ],
      ),
    ).toBe(4)
    const all = await operations.load('2026-12-11', '2026-12-17')
    expect(all.some((x) => x.used === 6)).toBe(true)
  })
  it('stores separate Drive folders for a project and its task', async () => {
    const db = core.readDB(),
      p = db.projects[0]!,
      t = db.tasks[0]!,
      link = 'https://drive.google.com/drive/folders/example'
    const a = await operations.drive('Project', p.name)
    await operations.saveDrive('Project', p.name, link, a.modified)
    expect((await operations.drive('Project', p.name)).url).toBe(link)
    expect((await operations.drive('Task', t.name)).url).toBe('')
    expect(() => httpsURL('javascript:alert(1)')).toThrow()
    expect(() => httpsURL('https://drive.google.com.evil.test/drive/folders/id', true)).toThrow()
    expect(() => httpsURL('https://drive.google.com/drive/u/0/my-drive', true)).toThrow()
  })
  it('requires scheduling time and a published permalink', async () => {
    const p = core.readDB().projects[0]!,
      post = {
        ...blankRecord(),
        project: p.name,
        title: 'Campaign',
        platform: 'Instagram',
        status: 'Scheduled',
      }
    await expect(operations.save('post', post)).rejects.toThrow('time')
    await expect(operations.save('post', { ...post, status: 'Published' })).rejects.toThrow('link')
  })
  it('only embeds recognized video providers', () => {
    expect(videoEmbed('https://youtu.be/dQw4w9WgXcQ')).toContain('youtube-nocookie.com')
    expect(videoEmbed('https://evil.test/embed')).toBe('')
  })
})
describe('planning sheet formulas', () => {
  it('evaluates cell references, arithmetic and range functions', () => {
    const rows = [
      ['2', '3', '=A1+B1*2'],
      ['4', '5', '=SUM(A1:B2)'],
      ['', '', '=AVERAGE(A1:B2)'],
    ]
    expect(cellValue(rows, 0, 2)).toBe('8')
    expect(cellValue(rows, 1, 2)).toBe('14')
    expect(cellValue(rows, 2, 2)).toBe('3.5')
  })
  it('rejects code, missing references, cycles and division by zero', () => {
    for (const formula of ['=fetch(1)', '=Z99', '=1/0', '=A1', '=SUM(B1:A1)'])
      expect(cellValue([[formula]], 0, 0)).toMatch(/^#/)
    expect(cellValue([['=B1', '=A1']], 0, 0)).toBe('#ERROR!')
  })
})

 describe('board diagram persistence', () => {
  it('keeps BPMN geometry, comments and attached connectors after saving', async () => {
    const project = core.readDB().projects[0]!.name
    const r = blankRecord(); r.project = project; r.title = 'Process map'
    const activity = newCard('activity'), event = newCard('event'), comment = newCard('comment')
    activity.x = 625; activity.width = 480; activity.color = '#aabbcc'; activity.text = 'Review request'
    comment.text = 'Confirm the approval owner'
    const arrow = newCard('arrow'); arrow.from = event.id; arrow.to = activity.id
    r.canvas.cards = [activity, event, comment, arrow]
    const saved = await operations.save('board', r)
    const loaded = await operations.get('board', saved.name)
    expect(loaded.canvas.cards).toEqual(r.canvas.cards)
  })
 })

describe('live project tasks on canvas', () => {
  it('links real tasks and reads task changes without changing canvas layout', async () => {
    const db = core.readDB(); core.saveDB(db)
    const task = db.tasks.find(t => t.project)!
    const r = blankRecord(); r.project = task.project; r.title = 'Live tasks'
    const c = newCard('task'); c.task = task.name; c.x = 712; r.canvas.cards = [c]
    const saved = await operations.save('board', r)
    const updated = await core.api.saveTask(task.project, { ...task, subject: 'Canvas task edit', status: 'Working' }, task)
    expect((await core.api.detail(task.project)).tasks.find(t => t.name === task.name)).toEqual(updated)
    const external = core.readDB(); const changed = external.tasks.find(t => t.name === task.name)!
    changed.status = 'Completed'; changed.modified = 'external-version'; core.saveDB(external)
    expect((await core.api.detail(task.project)).tasks.find(t => t.name === task.name)?.status).toBe('Completed')
    await expect(core.api.saveTask(task.project, { ...updated, status: 'Open' }, updated)).rejects.toThrow('changed')
    expect((await operations.get('board', saved.name)).canvas.cards[0]).toEqual(c)
  })
})
