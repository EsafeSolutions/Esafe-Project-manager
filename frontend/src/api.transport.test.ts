import { beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'

const fetchMock = vi.fn()
let call: typeof import('./api').call
let operations: typeof import('./operationsApi').operations
let taskAPI: typeof import('./api').api
let calendar: typeof import('./calendarApi').calendarApi

beforeAll(async () => {
  vi.stubGlobal('window', { esafeBoot: { mode: 'frappe', csrfToken: 'test-csrf-token' } })
  vi.stubGlobal('fetch', fetchMock)
  call = (await import('./api')).call
  taskAPI = (await import('./api')).api
  operations = (await import('./operationsApi')).operations
  calendar = (await import('./calendarApi')).calendarApi
})
beforeEach(() => {
  fetchMock.mockReset()
  fetchMock.mockImplementation(async () => new Response(JSON.stringify({ message: [] })))
})

describe('installed Frappe request transport', () => {
  it('scopes calendar mutations to the server session without client-supplied user IDs', async () => {
    await calendar.link(['TASK-1', 'TASK-2'])
    const [path, options] = fetchMock.mock.calls[0]!
    expect(path).toBe('/api/method/esafe_project_manager.calendar.link_tasks')
    expect(options.method).toBe('POST')
    expect(options.headers['X-Frappe-CSRF-Token']).toBe('test-csrf-token')
    expect(JSON.parse(options.body)).toEqual({ tasks: ['TASK-1', 'TASK-2'] })
    await calendar.disconnect()
    expect(fetchMock.mock.calls[1]![1].method).toBe('POST')
  })
  it('serializes selected task status filters as JSON and skips empty selections', async () => {
    await calendar.taskStatus([])
    expect(fetchMock).not.toHaveBeenCalled()
    await calendar.taskStatus(['TASK & / 1'])
    const url = new URL(fetchMock.mock.calls[0]![0], 'https://test.invalid')
    expect(JSON.parse(url.searchParams.get('tasks')!)).toEqual(['TASK & / 1'])
  })
  it('requests all accessible tasks without sending an unset project', async () => {
    await taskAPI.listTasks({
      scope: 'all',
      project: undefined,
      search: 'legacy',
      include_completed: 1,
      start: 100,
      page_length: 100,
    })
    const url = new URL(fetchMock.mock.calls[0]![0], 'https://test.invalid')
    expect(url.pathname).toBe('/api/method/esafe_project_manager.api.list_tasks')
    expect(url.searchParams.get('scope')).toBe('all')
    expect(url.searchParams.has('project')).toBe(false)
    expect(url.searchParams.get('start')).toBe('100')
    expect(url.searchParams.get('search')).toBe('legacy')
  })
  it('omits unset filters while preserving meaningful empty, zero and false values', async () => {
    await call(
      'list_records',
      { kind: 'board', project: undefined, task: null, search: '', offset: 0, enabled: false },
      false,
      'operations',
    )
    const url = new URL(fetchMock.mock.calls[0]![0], 'https://test.invalid')
    expect(url.searchParams.has('project')).toBe(false)
    expect(url.searchParams.has('task')).toBe(false)
    expect(url.searchParams.get('search')).toBe('')
    expect(url.searchParams.get('offset')).toBe('0')
    expect(url.searchParams.get('enabled')).toBe('false')
  })

  it('loads unfiltered operation pages without requesting Project or Task named undefined', async () => {
    for (const kind of ['board', 'checklist', 'post', 'allocation', 'appointment'] as const) {
      await operations.list(kind, { project: undefined, task: undefined })
    }
    expect(fetchMock).toHaveBeenCalledTimes(5)
    for (const [path] of fetchMock.mock.calls) {
      const url = new URL(path, 'https://test.invalid')
      expect(url.pathname).toBe('/api/method/esafe_project_manager.operations.list_records')
      expect(url.searchParams.has('project')).toBe(false)
      expect(url.searchParams.has('task')).toBe(false)
    }
  })

  it('keeps the selected project while omitting an unset task', async () => {
    await operations.list('board', { project: 'PROJ-0025', task: undefined })
    const url = new URL(fetchMock.mock.calls[0]![0], 'https://test.invalid')
    expect(url.searchParams.get('project')).toBe('PROJ-0025')
    expect(url.searchParams.has('task')).toBe(false)
  })

  it('preserves explicit null values in POST bodies and sends the CSRF token', async () => {
    await call('save_record', { data: { task: null }, optional: undefined }, true, 'operations')
    const [path, options] = fetchMock.mock.calls[0]!
    expect(path).toBe('/api/method/esafe_project_manager.operations.save_record')
    expect(options.method).toBe('POST')
    expect(JSON.parse(options.body)).toEqual({ data: { task: null } })
    expect(options.headers['X-Frappe-CSRF-Token']).toBe('test-csrf-token')
  })
})


describe('company selection', () => {
  it('sends the active company to project, task, and operations lists', async () => {
    const { session } = await import('./api')
    session.company = 'Second Company'
    try {
      await taskAPI.projects()
      await taskAPI.myTasks()
      await taskAPI.listTasks({ scope: 'all', start: 100 })
      await operations.list('board')
      for (const [path] of fetchMock.mock.calls) {
        expect(new URL(path, 'https://test.invalid').searchParams.get('company')).toBe('Second Company')
      }
      expect(fetchMock).toHaveBeenCalledTimes(4)
    } finally {
      session.company = ''
    }
  })
})
