export type Kind =
  'resource' | 'allocation' | 'appointment' | 'checklist' | 'template' | 'board' | 'post'
export interface Item {
  item_key: string
  label: string
  category: string
  required: boolean | number
  photo_required: boolean | number
  result: 'Pending' | 'Pass' | 'Fail' | 'N/A'
  notes: string
}
export interface Card {
  id: string
  type: 'note' | 'document' | 'table' | 'media' | 'image' | 'activity' | 'event' | 'gateway' | 'annotation' | 'comment' | 'point' | 'line' | 'arrow' | 'task'
  title: string
  text: string
  x: number
  y: number
  task: string
  url: string
  file: string
  width?: number
  height?: number
  color?: string
  from?: string
  to?: string
  rows: string[][]
}
export interface OpRecord {
  task_title?: string
  name: string
  modified: string
  can_write: boolean
  project: string
  task: string
  company: string
  title: string
  status: string
  display_name: string
  user: string
  employee_id: string
  department: string
  enabled: boolean | number
  timezone: string
  daily_hours: number
  working_days: string
  work_start: string
  work_end: string
  exceptions: { day: string; hours: number }[]
  resource: string
  allocation_date: string
  hours: number
  notes: string
  start_local: string
  end_local: string
  start_utc: string
  end_utc: string
  items: Item[]
  reopen_reason: string
  canvas: { cards: Card[] }
  platform: string
  publish_at: string
  caption: string
  script: string
  asset_url: string
  published_url: string
}
export interface Evidence {
  name: string
  item_key: string
  file: string
  url: string
  caption: string
}
export function blankRecord(): OpRecord {
  return {
    name: '',
    modified: '',
    can_write: true,
    project: '',
    task: '',
    company: '',
    title: '',
    status: 'Draft',
    display_name: '',
    user: '',
    employee_id: '',
    department: '',
    enabled: 1,
    timezone: 'Asia/Colombo',
    daily_hours: 8,
    working_days: '0,1,2,3,4',
    work_start: '09:00',
    work_end: '17:00',
    exceptions: [],
    resource: '',
    allocation_date: '',
    hours: 4,
    notes: '',
    start_local: '',
    end_local: '',
    start_utc: '',
    end_utc: '',
    items: [],
    reopen_reason: '',
    canvas: { cards: [] },
    platform: 'Instagram',
    publish_at: '',
    caption: '',
    script: '',
    asset_url: '',
    published_url: '',
  }
}
export function newItem(): Item {
  return {
    item_key: crypto.randomUUID(),
    label: '',
    category: 'General',
    required: 1,
    photo_required: 0,
    result: 'Pending',
    notes: '',
  }
}
export function newCard(type: Card['type'], index = 0): Card {
  return {
    id: crypto.randomUUID(),
    type,
    title:
      type === 'document' ? 'Script & plan' : type === 'table' ? 'Planning table' : 'New ' + type,
    text: '',
    x: 40 + (index % 3) * 360,
    y: 40 + Math.floor(index / 3) * 340,
    task: '',
    url: '',
    file: '',
    rows: [
      ['Item', 'Owner', 'Status'],
      ['', '', ''],
      ['', '', ''],
    ],
  }
}
