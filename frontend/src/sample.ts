import { addDays, today } from './domain'
import type { Boot, Project, Task } from './types'
export const sampleBoot: Boot = {
  user: 'arshad@example.test',
  companies: [{ name: 'ESAFE Demo' }],
  customers: [
    { name: 'Apex Logistics', customer_name: 'Apex Logistics' },
    { name: 'Nova Retail', customer_name: 'Nova Retail' },
    { name: 'Greenfield Manufacturing', customer_name: 'Greenfield Manufacturing' },
    { name: 'Summit Capital', customer_name: 'Summit Capital' },
  ],
  users: [
    { name: 'arshad@example.test', full_name: 'Arshad' },
    { name: 'sara@example.test', full_name: 'Sara' },
    { name: 'ali@example.test', full_name: 'Ali' },
  ],
  ai_enabled: false,
  can_create_project: true,
  can_create_task: true,
  can_manage_settings: false,
  can_manage_resources: true,
}
export function sampleData(): {
  projects: Project[]
  tasks: Task[]
  drafts: Record<string, { plan: import('./types').Plan; company: string; project?: string }>
  handovers?: Record<string, import('./types').HandoverLink>
} {
  const names = [
    'Warehouse CCTV installation',
    'Customer portal launch',
    'Annual safety inspection',
    'Office network upgrade',
  ]
  const taskNames = [
    [
      'Confirm scope and acceptance criteria',
      'Complete site survey',
      'Install cameras and cabling',
      'Test coverage and recording',
      'Customer training and handover',
    ],
    [
      'Map customer journeys',
      'Design the portal experience',
      'Build account and request flows',
      'Review and launch',
    ],
    [
      'Review previous inspection findings',
      'Schedule site visits',
      'Inspect fire and emergency systems',
      'Record findings and corrective actions',
      'Issue inspection report',
    ],
    [
      'Document network requirements',
      'Install and configure equipment',
      'Validate connectivity and hand over',
    ],
  ]
  const modified = new Date().toISOString()
  const projects: Project[] = names.map((project_name, i) => ({
    name: `ESAFE-DEMO-${i + 1}`,
    project_name,
    status: i === 3 ? 'Completed' : 'Open',
    company: 'ESAFE Demo',
    customer: sampleBoot.customers[i]!.name,
    notes: [
      'Deliver a reliable 32-camera surveillance system, with clear acceptance criteria and a complete customer handover.',
      'Create a simpler customer experience for requests and account information.',
      'Complete the annual safety inspection and document corrective actions.',
      'Upgrade office connectivity and hand over the network documentation.',
    ][i]!,
    expected_start_date: addDays(today(), -7),
    expected_end_date: addDays(today(), [18, 28, 35, -2][i]!),
    esafe_health: ['On track', 'At risk', 'Planning', 'On track'][i] as Project['esafe_health'],
    modified,
  }))
  const tasks: Task[] = taskNames.flatMap((names, p) =>
    names.map((subject, i) => ({
      name: `DEMO-TASK-${p}-${i}`,
      project: projects[p]!.name,
      subject,
      status: (p === 3 || (p === 0 && i < 2)
        ? 'Completed'
        : i === 2
          ? 'Working'
          : 'Open') as Task['status'],
      priority: i === 2 ? 'High' : 'Medium',
      description:
        'Review the agreed scope, document the result, and attach the relevant evidence before requesting review.',
      exp_start_date: addDays(today(), i),
      exp_end_date: addDays(today(), p === 0 ? i + 1 : 10 + i),
      expected_time: [4, 8, 24, 8, 4][i] ?? 4,
      esafe_section: i < 2 ? 'Discovery' : i < 4 ? 'Delivery' : 'Handover',
      esafe_owner: sampleBoot.users[(p + i) % 3]!.name,
      modified,
    })),
  )
  return { projects, tasks, drafts: {} }
}
