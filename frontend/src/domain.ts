import { projectTemplates } from './projectTemplates'
import type { Plan, TaskStatus } from './types'
export const statuses: TaskStatus[] = ['Open', 'Working', 'Pending Review', 'Completed']
export const statusLabel: Record<TaskStatus, string> = {
  Open: 'Ready',
  Working: 'In progress',
  'Pending Review': 'In review',
  Overdue: 'Overdue',
  Template: 'Template',
  Completed: 'Done',
  Cancelled: 'Cancelled',
}
export function today() {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
export function addDays(value: string, days: number) {
  const d = new Date(`${value}T12:00:00Z`)
  d.setUTCDate(d.getUTCDate() + days)
  return d.toISOString().slice(0, 10)
}
export function dateLabel(value?: string | null) {
  return value
    ? new Intl.DateTimeFormat('en', { month: 'short', day: 'numeric', year: 'numeric' }).format(
        new Date(value.slice(0, 10) + 'T12:00:00'),
      )
    : 'No due date'
}
export function validatePlan(plan: Plan): string | null {
  if (!plan.title?.trim() || plan.title.length > 140)
    return 'Enter a project title of at most 140 characters.'
  const validDate = (s: string) =>
    /^\d{4}-\d{2}-\d{2}$/.test(s) &&
    !Number.isNaN(Date.parse(s)) &&
    new Date(s).toISOString().slice(0, 10) === s
  if (!validDate(plan.start_date)) return 'Enter a valid project start date.'
  if (plan.summary.length > 5000) return 'Keep the summary within 5000 characters.'
  if (!plan.tasks.length || plan.tasks.length > 80) return 'A plan needs between 1 and 80 tasks.'
  const ids = new Map(plan.tasks.map((t) => [t.id, t]))
  if (ids.size !== plan.tasks.length) return 'Task IDs must be unique.'
  for (const task of plan.tasks) {
    if (
      !task.id ||
      !task.title.trim() ||
      task.title.length > 140 ||
      !task.section.trim() ||
      task.section.length > 100
    )
      return 'Each task needs a title and section within the field limits.'
    if (!Number.isFinite(task.hours) || task.hours < 0 || task.hours > 10000)
      return 'Effort must be between 0 and 10000 hours.'
    if (
      !validDate(task.start_date) ||
      !validDate(task.due_date) ||
      task.start_date < plan.start_date ||
      task.due_date < task.start_date
    )
      return 'Check task dates: tasks must start on or after the project and finish after they start.'
    if (new Set(task.depends_on).size !== task.depends_on.length)
      return 'Duplicate dependencies are not allowed.'
    if (task.depends_on.some((id) => !ids.has(id)))
      return 'A dependency references an unknown task.'
  }
  const visited = new Set<string>(),
    visiting = new Set<string>()
  const visit = (id: string): boolean => {
    if (visiting.has(id)) return false
    if (visited.has(id)) return true
    visiting.add(id)
    for (const dep of ids.get(id)!.depends_on) if (!visit(dep)) return false
    visiting.delete(id)
    visited.add(id)
    return true
  }
  for (const id of ids.keys()) if (!visit(id)) return 'Task dependencies contain a cycle.'
  for (const task of plan.tasks)
    if (task.depends_on.some((id) => ids.get(id)!.due_date > task.start_date))
      return 'A dependent task starts before its prerequisite finishes.'
  return null
}
export function templatePlan(brief: string, start: string, templateId = ''): Plan {
  const items: [string, string, number][] = [
    ['Discovery', 'Confirm scope and acceptance criteria', 4],
    ['Discovery', 'Survey requirements and dependencies', 8],
    ['Planning', 'Approve delivery plan and resources', 4],
    ['Delivery', 'Execute the agreed deliverables', 24],
    ['Review', 'Test deliverables and record evidence', 8],
    ['Handover', 'Obtain acceptance and hand over', 4],
  ]
  const selected = templateId ? projectTemplates.find((t) => t.id === templateId) : undefined
  if (templateId && !selected) throw new Error('Unknown project template.')
  const rows: [string, string, number][] = selected ? selected.tasks.map((t) => [t.section, t.title, t.hours]) : items
  return {
    title: brief.split('\n')[0]!.slice(0, 140),
    summary: brief.slice(0, 5000),
    start_date: start,
    assumptions: [
      'Template draft, not AI generated. Replace generic deliverables with your actual scope.',
      'Effort and dates are placeholders for review; holidays and capacity are not calculated.',
    ],
    tasks: rows.map(([section, title, hours], i) => ({
      id: `t${i + 1}`,
      title,
      section,
      hours,
      start_date: addDays(start, i * 2),
      due_date: addDays(start, i * 2 + 1),
      depends_on: i ? [`t${i}`] : [],
    })),
  }
}
