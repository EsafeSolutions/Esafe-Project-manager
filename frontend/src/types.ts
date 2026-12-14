export type TaskStatus =
  'Open' | 'Working' | 'Pending Review' | 'Overdue' | 'Template' | 'Completed' | 'Cancelled'
export type Health = 'Planning' | 'On track' | 'At risk' | 'Off track'
export interface Project {
  name: string
  project_name: string
  status: 'Open' | 'On hold' | 'Completed' | 'Cancelled'
  company: string
  customer: string | null
  notes: string
  expected_start_date: string | null
  expected_end_date: string | null
  esafe_health: Health
  modified: string
  percent_complete?: number
  task_count?: number
  completed_count?: number
}
export interface Task {
  name: string
  subject: string
  project: string
  status: TaskStatus
  priority: 'Low' | 'Medium' | 'High' | 'Urgent'
  description: string
  exp_start_date: string | null
  exp_end_date: string | null
  expected_time: number
  esafe_section: string
  esafe_owner: string | null
  modified: string
}
export type TaskInput = Omit<Task, 'name' | 'modified' | 'project'>
export interface TaskPage {
  tasks: Task[]
  has_more: boolean
  start: number
  page_length: number
  native_assignments_available: boolean
}
export type ProjectInput = Pick<
  Project,
  'project_name' | 'company' | 'customer' | 'notes' | 'expected_start_date' | 'expected_end_date'
>
export interface PlanTask {
  id: string
  title: string
  section: string
  hours: number
  start_date: string
  due_date: string
  depends_on: string[]
}
export interface Plan {
  title: string
  summary: string
  start_date: string
  assumptions: string[]
  tasks: PlanTask[]
}
export interface Draft {
  name: string
  plan: Plan
  engine: 'Template' | 'OpenAI'
}
export interface Boot {
  user: string
  companies: { name: string }[]
  customers: { name: string; customer_name: string }[]
  users: { name: string; full_name: string }[]
  ai_enabled: boolean
  can_create_project: boolean
  can_create_task: boolean
  can_manage_settings: boolean
  can_manage_resources?: boolean
}
export type SourceKind = 'deal' | 'ticket'
export interface HandoverTarget {
  target_type: 'Project' | 'Task'
  target_name: string
  project: string
  title: string
  status: string
  restricted?: false
}
export interface SourceRecord {
  kind: SourceKind
  name: string
  title: string
  status: string
  status_type: string
  modified: string
  eligible: boolean
  reason: string | null
  can_convert: boolean
  link: HandoverTarget | { restricted: true } | null
  description?: string
  customer_label?: string | null
  suggested_customer?: string | null
  mapping_error?: string | null
}
export interface ConnectorCapability {
  installed: boolean
  available: boolean
  reason: string | null
}
export type ConnectorCapabilities = Record<SourceKind, ConnectorCapability>
export interface HandoverLink extends HandoverTarget {
  kind: SourceKind
  source_name: string
  source_status: string
}
declare global {
  interface Window {
    esafeBoot?: { mode: 'frappe'; csrfToken: string }
  }
}
