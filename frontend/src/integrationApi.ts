import { api, call, isPreview, readDB, saveDB } from './api'
import { sampleSources } from './integrationSample'
import { customerError, handoverEligibility } from './integrationPolicy'
import type {
  ConnectorCapabilities,
  HandoverLink,
  HandoverTarget,
  ProjectInput,
  SourceKind,
  SourceRecord,
  TaskInput,
} from './types'

type Conversion = HandoverTarget & { already_linked: boolean }
const inFlight = new Map<string, Promise<Conversion>>()
async function once(key: string, action: () => Promise<Conversion>): Promise<Conversion> {
  const pending = inFlight.get(key)
  if (pending) return { ...(await pending), already_linked: true }
  const work = action()
  inFlight.set(key, work)
  try {
    return await work
  } finally {
    inFlight.delete(key)
  }
}
const remote = <T>(method: string, args: object = {}, mutation = false) =>
  call<T>(method, args, mutation, 'integrations')
function source(kind: SourceKind, name: string): SourceRecord {
  const item = sampleSources.find((s) => s.kind === kind && s.name === name)
  if (!item) throw new Error('Source record not found.')
  const result = structuredClone(item),
    link = readDB().handovers?.[`${kind}:${name}`]
  if (link) {
    const db = readDB()
    const target =
      link.target_type === 'Project'
        ? db.projects.find((p) => p.name === link.target_name)
        : db.tasks.find((t) => t.name === link.target_name)
    if (!target) result.link = { restricted: true }
    else result.link = { ...link, status: target.status }
  }
  return result
}
function check(kind: SourceKind, name: string, modified: string, approved: boolean): SourceRecord {
  const item = source(kind, name)
  if (!approved)
    throw new Error('Review the target scope and confirm the handover before creating records.')
  if (item.modified !== modified)
    throw new Error(
      'The source changed after you opened it. Reload and review the latest revision.',
    )
  const reason = handoverEligibility(kind, item.status_type)
  if (reason) throw new Error(reason)
  return item
}
function existing(kind: SourceKind, name: string): Conversion | null {
  const link = source(kind, name).link
  if (!link) return null
  if (link.restricted)
    throw new Error(
      'The linked delivery record is unavailable. Ask an authorized user to check it.',
    )
  return { ...link, already_linked: true }
}
function record(kind: SourceKind, item: SourceRecord, target: HandoverTarget): Conversion {
  const db = readDB()
  db.handovers ??= {}
  db.handovers[`${kind}:${item.name}`] = {
    kind,
    source_name: item.name,
    source_status: item.status,
    ...target,
  }
  saveDB(db)
  return { ...target, already_linked: false }
}

export const integrationApi = {
  async capabilities(): Promise<ConnectorCapabilities> {
    return isPreview
      ? {
          deal: { installed: true, available: true, reason: null },
          ticket: { installed: true, available: true, reason: null },
        }
      : remote('capabilities')
  },
  async sources(
    kind: SourceKind,
    offset = 0,
  ): Promise<{ items: SourceRecord[]; has_more: boolean; offset: number }> {
    return isPreview
      ? {
          items: sampleSources.filter((s) => s.kind === kind).map((s) => source(kind, s.name)),
          has_more: false,
          offset: 0,
        }
      : remote('sources', { kind, offset })
  },
  async detail(kind: SourceKind, name: string): Promise<SourceRecord> {
    return isPreview ? source(kind, name) : remote('source_detail', { kind, name })
  },
  async convertDeal(
    name: string,
    modified: string,
    data: ProjectInput,
    approved: boolean,
  ): Promise<Conversion> {
    if (!isPreview) return remote('convert_deal', { name, modified, data, approved }, true)
    return once(`deal:${name}`, async () => {
      const found = existing('deal', name)
      if (found) return found
      const item = check('deal', name, modified, approved),
        error = customerError(item.suggested_customer, data.customer, true)
      if (error) throw new Error(error)
      const project = await api.createProject(data)
      return record('deal', item, {
        target_type: 'Project',
        target_name: project.name,
        project: project.name,
        title: project.project_name,
        status: project.status,
      })
    })
  },
  async convertTicket(
    name: string,
    modified: string,
    project: string,
    data: TaskInput,
    approved: boolean,
  ): Promise<Conversion> {
    if (!isPreview)
      return remote('convert_ticket', { name, modified, project, data, approved }, true)
    return once(`ticket:${name}`, async () => {
      const found = existing('ticket', name)
      if (found) return found
      const item = check('ticket', name, modified, approved),
        parent = (await api.detail(project)).project
      if (parent.status !== 'Open')
        throw new Error('Choose an open delivery project for this support task.')
      const error = customerError(item.suggested_customer, parent.customer, !!item.customer_label)
      if (error) throw new Error(error)
      const task = await api.saveTask(project, { ...data, status: 'Open' })
      return record('ticket', item, {
        target_type: 'Task',
        target_name: task.name,
        project,
        title: task.subject,
        status: task.status,
      })
    })
  },
  async targetLinks(target_type: 'Project' | 'Task', name: string): Promise<HandoverLink[]> {
    if (!isPreview) return remote('target_links', { target_type, name })
    const db = readDB()
    return Object.values(db.handovers ?? {})
      .filter((link) =>
        target_type === 'Project'
          ? link.project === name
          : link.target_type === 'Task' && link.target_name === name,
      )
      .map((link) => {
        const item = source(link.kind, link.source_name)
        return {
          ...link,
          source_status: item.status,
          status: item.link && !item.link.restricted ? item.link.status : link.status,
        }
      })
  },
}
