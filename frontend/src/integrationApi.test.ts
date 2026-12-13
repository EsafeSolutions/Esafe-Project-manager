import { beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ProjectInput, TaskInput } from './types'

const storage = new Map<string, string>()
let integrations: typeof import('./integrationApi').integrationApi
let api: typeof import('./api').api
let readDB: typeof import('./api').readDB
const projectData: ProjectInput = {
  project_name: 'Reviewed CRM delivery',
  company: 'ESAFE Demo',
  customer: 'Apex Logistics',
  notes: 'Approved delivery scope',
  expected_start_date: '2026-12-10',
  expected_end_date: null,
}
const taskData: TaskInput = {
  subject: 'Investigate recording gaps',
  status: 'Completed',
  priority: 'High',
  description: 'Reviewed troubleshooting scope',
  exp_start_date: null,
  exp_end_date: null,
  expected_time: 4,
  esafe_section: 'Support',
  esafe_owner: null,
}
beforeAll(async () => {
  vi.stubGlobal('window', {})
  vi.stubGlobal('localStorage', {
    getItem: (key: string) => storage.get(key) ?? null,
    setItem: (key: string, value: string) => storage.set(key, value),
  })
  integrations = (await import('./integrationApi')).integrationApi
  const module = await import('./api')
  api = module.api
  readDB = module.readDB
})
beforeEach(() => storage.clear())
describe('handover preview workflows', () => {
  it('converts a custom-labelled won deal exactly once, including concurrent clicks', async () => {
    const source = await integrations.detail('deal', 'CRM-DEAL-DEMO-1')
    expect(source.status).toBe('Contract signed')
    const firstCount = readDB().projects.length
    const [a, b] = await Promise.all([
      integrations.convertDeal(source.name, source.modified, projectData, true),
      integrations.convertDeal(source.name, source.modified, projectData, true),
    ])
    expect(a.project).toBe(b.project)
    expect(b.already_linked).toBe(true)
    expect(readDB().projects).toHaveLength(firstCount + 1)
    expect((await integrations.targetLinks('Project', a.project))[0]?.source_name).toBe(source.name)
  })
  it('requires explicit review and a fresh source revision', async () => {
    const source = await integrations.detail('deal', 'CRM-DEAL-DEMO-1')
    await expect(
      integrations.convertDeal(source.name, source.modified, projectData, false),
    ).rejects.toThrow('confirm')
    await expect(
      integrations.convertDeal(source.name, 'old revision', projectData, true),
    ).rejects.toThrow('source changed')
    expect(readDB().projects).toHaveLength(4)
  })
  it('rejects an ongoing deal and an incorrect customer without creating records', async () => {
    const ongoing = await integrations.detail('deal', 'CRM-DEAL-DEMO-3')
    await expect(
      integrations.convertDeal(ongoing.name, ongoing.modified, projectData, true),
    ).rejects.toThrow('classified as Won')
    const won = await integrations.detail('deal', 'CRM-DEAL-DEMO-1')
    await expect(
      integrations.convertDeal(
        won.name,
        won.modified,
        { ...projectData, customer: 'Nova Retail' },
        true,
      ),
    ).rejects.toThrow('does not match')
    expect(readDB().projects).toHaveLength(4)
  })
  it('creates one open task, preserves ticket state, and shows live task progress', async () => {
    const source = await integrations.detail('ticket', 'HD-DEMO-1042')
    const snapshot = structuredClone(source)
    const count = readDB().tasks.length
    const result = await integrations.convertTicket(
      source.name,
      source.modified,
      'ESAFE-DEMO-1',
      taskData,
      true,
    )
    const retry = await integrations.convertTicket(
      source.name,
      source.modified,
      'ESAFE-DEMO-1',
      taskData,
      true,
    )
    expect(retry.target_name).toBe(result.target_name)
    expect(readDB().tasks).toHaveLength(count + 1)
    const task = readDB().tasks.find((t) => t.name === result.target_name)!
    expect(task.status).toBe('Open')
    await api.saveTask(task.project, { ...task, status: 'Completed' }, task)
    const after = await integrations.detail('ticket', source.name)
    expect(after.status).toBe(snapshot.status)
    expect(after.modified).toBe(snapshot.modified)
    expect(after.link && !after.link.restricted && after.link.status).toBe('Completed')
  })
  it('blocks closed tickets and mismatched customer projects', async () => {
    const closed = await integrations.detail('ticket', 'HD-DEMO-1040')
    await expect(
      integrations.convertTicket(closed.name, closed.modified, 'ESAFE-DEMO-1', taskData, true),
    ).rejects.toThrow('Reopen')
    const active = await integrations.detail('ticket', 'HD-DEMO-1042')
    await expect(
      integrations.convertTicket(active.name, active.modified, 'ESAFE-DEMO-2', taskData, true),
    ).rejects.toThrow('does not match')
    expect(readDB().tasks).toHaveLength(17)
  })
  it('requires explicit customer selection for an unmapped won deal', async () => {
    const source = await integrations.detail('deal', 'CRM-DEAL-DEMO-2')
    await expect(
      integrations.convertDeal(
        source.name,
        source.modified,
        { ...projectData, customer: null },
        true,
      ),
    ).rejects.toThrow('existing ERPNext customer')
  })
})
