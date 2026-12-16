import { reactive } from 'vue'
import type { Boot, Draft, Plan, Project, ProjectInput, Task, TaskInput, TaskPage } from './types'
import { sampleBoot, sampleData } from './sample'
import { templatePlan, validatePlan } from './domain'
export const isPreview = window.esafeBoot?.mode !== 'frappe'
const key = 'esafe-preview-v1'
type DB = ReturnType<typeof sampleData>
export function readDB(): DB {
  const stored = localStorage.getItem(key)
  return stored ? JSON.parse(stored) : sampleData()
}
export function saveDB(db: DB) {
  localStorage.setItem(key, JSON.stringify(db))
}
function stamp() {
  return new Date().toISOString() + ':' + crypto.randomUUID().slice(0, 8)
}
export async function call<T>(
  method: string,
  args: object = {},
  mutation = false,
  namespace = 'api',
): Promise<T> {
  const path = `/api/method/esafe_project_manager.${namespace}.${method}`
  // Optional filters must be absent, rather than literal "undefined" / "null" record names.
  const query = new URLSearchParams(
    Object.entries(args)
      .filter(([, value]) => value !== undefined && value !== null)
      .map(([key, value]) => [key, String(value)]),
  )
  const options: RequestInit = {
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
      'X-Frappe-CSRF-Token': window.esafeBoot?.csrfToken ?? '',
    },
  }
  const response = await fetch(
    mutation ? path : path + '?' + query,
    mutation ? { ...options, method: 'POST', body: JSON.stringify(args) } : options,
  )
  const data = await response.json().catch(() => ({}))
  if (!response.ok || data.exc) {
    let message =
      response.status === 403
        ? 'You do not have permission for this action.'
        : 'The request failed. Reload or try again.'
    try {
      const items = JSON.parse(data._server_messages || '[]')
      if (items.length) message = JSON.parse(items[0]).message.replace(/<[^>]*>/g, '')
    } catch {
      /* use safe fallback */
    }
    throw new Error(message)
  }
  return data.message as T
}
function enrich(db: DB, p: Project): Project {
  const tasks = db.tasks.filter((t) => t.project === p.name)
  const done = tasks.filter((t) => t.status === 'Completed').length
  return {
    ...p,
    task_count: tasks.length,
    completed_count: done,
    percent_complete: tasks.length ? Math.round((done / tasks.length) * 100) : 0,
  }
}
export const session = reactive<{ boot: Boot | null; company: string }>({ boot: null, company: '' })
export const api = {
  async bootstrap(): Promise<Boot> {
    return isPreview ? structuredClone(sampleBoot) : call('bootstrap')
  },
  async projects(): Promise<Project[]> {
    if (!isPreview) return call('list_projects', { company: session.company || undefined })
    const db = readDB()
    return db.projects
      .filter((p) => !session.company || p.company === session.company)
      .map((p) => enrich(db, p))
  },
  async detail(name: string): Promise<{ project: Project; tasks: Task[]; can_write: boolean }> {
    if (!isPreview) return call('project_detail', { name })
    const db = readDB(),
      project = db.projects.find((p) => p.name === name)
    if (!project) throw new Error('Project not found.')
    return {
      project: enrich(db, project),
      tasks: db.tasks.filter((t) => t.project === name),
      can_write: true,
    }
  },
  async myTasks(): Promise<Task[]> {
    return isPreview
      ? readDB().tasks.filter(
          (t) =>
            t.esafe_owner === sampleBoot.user &&
            (!session.company ||
              readDB().projects.some((p) => p.name === t.project && p.company === session.company)),
        )
      : call('my_tasks', { company: session.company || undefined })
  },
  async listTasks(
    filters: {
      scope?: 'mine' | 'all'
      project?: string
      search?: string
      include_completed?: number
      start?: number
      page_length?: number
    } = {},
  ): Promise<TaskPage> {
    if (!isPreview) return call('list_tasks', { ...filters, company: session.company || undefined })
    const start = filters.start || 0,
      page_length = filters.page_length || 100
    const tasks = readDB().tasks.filter(
      (t) =>
        (!session.company ||
          readDB().projects.some((p) => p.name === t.project && p.company === session.company)) &&
        (filters.scope === 'all' || t.esafe_owner === sampleBoot.user) &&
        (!filters.project || t.project === filters.project) &&
        (!filters.search || t.subject.toLowerCase().includes(filters.search.toLowerCase())) &&
        (filters.include_completed || !['Completed', 'Cancelled'].includes(t.status)),
    )
    return {
      tasks: tasks.slice(start, start + page_length),
      has_more: tasks.length > start + page_length,
      start,
      page_length,
      native_assignments_available: true,
    }
  },
  async createProject(data: ProjectInput): Promise<Project> {
    if (!isPreview) return call('create_project', { data }, true)
    const db = readDB()
    if (!data.project_name.trim()) throw new Error('Enter a project name.')
    if (
      data.expected_start_date &&
      data.expected_end_date &&
      data.expected_end_date < data.expected_start_date
    )
      throw new Error('Due date must follow the start date.')
    const p: Project = {
      ...data,
      name: crypto.randomUUID(),
      modified: stamp(),
      status: 'Open',
      esafe_health: 'Planning',
    }
    db.projects.unshift(p)
    saveDB(db)
    return p
  },
  async updateProject(
    p: Project,
    status: Project['status'],
    esafe_health: Project['esafe_health'],
  ): Promise<Project> {
    if (!isPreview)
      return call(
        'update_project',
        { name: p.name, data: { status, esafe_health }, modified: p.modified },
        true,
      )
    const db = readDB()
    const item = db.projects.find((x) => x.name === p.name)
    if (!item || item.modified !== p.modified)
      throw new Error('This project changed. Reload before saving.')
    Object.assign(item, { status, esafe_health, modified: stamp() })
    saveDB(db)
    return enrich(db, item)
  },
  async saveTask(project: string, data: TaskInput, existing?: Task): Promise<Task> {
    if (!isPreview)
      return existing
        ? call('update_task', { name: existing.name, data, modified: existing.modified }, true)
        : call('create_task', { project, data }, true)
    if (!data.subject.trim()) throw new Error('Enter a task title.')
    if (
      !Number.isFinite(data.expected_time) ||
      data.expected_time < 0 ||
      data.expected_time > 10000
    )
      throw new Error('Check the effort hours.')
    if (data.exp_start_date && data.exp_end_date && data.exp_end_date < data.exp_start_date)
      throw new Error('Task due date must follow its start date.')
    const db = readDB(),
      index = existing ? db.tasks.findIndex((t) => t.name === existing.name) : -1
    if (existing && (index < 0 || db.tasks[index]!.modified !== existing.modified))
      throw new Error('This task changed. Reload before saving.')
    const task: Task = {
      ...data,
      project,
      name: existing?.name ?? crypto.randomUUID(),
      modified: stamp(),
    }
    if (index >= 0) db.tasks[index] = task
    else db.tasks.push(task)
    saveDB(db)
    return task
  },
  async preview(
    brief: string,
    start_date: string,
    company: string,
    engine: 'Template' | 'OpenAI',
    template_id = '',
  ): Promise<Draft> {
    if (!isPreview) return call('preview_plan', { brief, start_date, company, engine, template_id }, true)
    if (engine === 'OpenAI') throw new Error('AI is available only on a configured Frappe site.')
    const plan = templatePlan(brief, start_date, template_id),
      error = validatePlan(plan)
    if (error) throw new Error(error)
    const name = crypto.randomUUID(),
      db = readDB()
    db.drafts[name] = { plan, company }
    saveDB(db)
    return { name, plan, engine: 'Template' }
  },
  async apply(name: string, plan: Plan): Promise<{ project: string; already_applied: boolean }> {
    if (!isPreview) return call('apply_plan', { name, plan }, true)
    const error = validatePlan(plan)
    if (error) throw new Error(error)
    const db = readDB(),
      draft = db.drafts[name]
    if (!draft) throw new Error('Draft not found. Generate a new draft.')
    if (draft.project) return { project: draft.project, already_applied: true }
    const project: Project = {
      name: crypto.randomUUID(),
      project_name: plan.title,
      status: 'Open',
      company: draft.company,
      customer: null,
      notes: plan.summary,
      expected_start_date: plan.start_date,
      expected_end_date: plan.tasks.reduce(
        (date, t) => (t.due_date > date ? t.due_date : date),
        plan.start_date,
      ),
      esafe_health: 'Planning',
      modified: stamp(),
    }
    const tasks: Task[] = plan.tasks.map((t) => ({
      name: crypto.randomUUID(),
      project: project.name,
      subject: t.title,
      description: '',
      status: 'Open',
      priority: 'Medium',
      exp_start_date: t.start_date,
      exp_end_date: t.due_date,
      expected_time: t.hours,
      esafe_section: t.section,
      esafe_owner: null,
      modified: stamp(),
    }))
    db.projects.unshift(project)
    db.tasks.push(...tasks)
    draft.project = project.name
    draft.plan = plan
    saveDB(db)
    return { project: project.name, already_applied: false }
  },
}
