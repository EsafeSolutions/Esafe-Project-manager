import { call, isPreview, readDB, saveDB, session } from './api'
import { today, addDays } from './domain'
import {
  blankRecord,
  newItem,
  newCard,
  type Kind,
  type OpRecord,
  type Evidence,
} from './operationsTypes'
import { capacity, localUTC, validateItems, httpsURL, workload } from './operationsDomain'
const storage = 'esafe-operations-v1'
interface Store {
  version?: number
  records: Record<Kind, OpRecord[]>
  evidence: Record<string, Evidence[]>
  drive: Record<string, { url: string; modified: string }>
}
const stamp = () => new Date().toISOString() + ':' + crypto.randomUUID().slice(0, 8)
function initial(): Store {
  const core = readDB(),
    p =
      core.projects.find((p) => core.tasks.some((t) => t.project === p.name)) || core.projects[0]!,
    task =
      core.tasks.find((t) => t.project === p.name && t.status === 'Working') ||
      core.tasks.find((t) => t.project === p.name)!
  saveDB(core)
  const records: Store['records'] = {
    resource: [],
    allocation: [],
    appointment: [],
    checklist: [],
    template: [],
    board: [],
    post: [],
  }
  records.resource = (session.boot?.users || []).map((u, i) => ({
    ...blankRecord(),
    name: 'RESOURCE-DEMO-' + i,
    modified: stamp(),
    display_name: u.full_name,
    user: u.name,
    company: p.company,
    department: i ? 'Field team' : 'Projects',
  }))
  let day = today()
  while (!capacity(records.resource[0] || blankRecord(), day)) day = addDays(day, 1)
  if (records.resource[0])
    records.allocation.push({
      ...blankRecord(),
      name: 'ALLOCATION-DEMO-1',
      modified: stamp(),
      project: p.name,
      task: task.name,
      company: p.company,
      resource: records.resource[0].name,
      allocation_date: day,
      hours: 6,
      status: 'Planned',
    })
  const item = {
    ...newItem(),
    label: 'Check installation against the agreed scope',
    photo_required: 1,
  }
  records.checklist.push({
    ...blankRecord(),
    name: 'CHECKLIST-DEMO-1',
    modified: stamp(),
    title: 'Installation quality check',
    project: p.name,
    task: task.name,
    company: p.company,
    status: 'In progress',
    items: [item, { ...newItem(), label: 'Record customer handover notes' }],
  })
  records.template.push({
    ...blankRecord(),
    name: 'TEMPLATE-DEMO-1',
    modified: stamp(),
    title: 'Site visit & acceptance',
    company: p.company,
    items: [
      { ...newItem(), label: 'Confirm safe access to the work area' },
      { ...newItem(), label: 'Photograph completed work', photo_required: 1 },
      { ...newItem(), label: 'Confirm acceptance and follow-up actions' },
    ],
  })
  const note = {
    ...newCard('note'),
    title: 'Campaign direction',
    text: 'Plan the customer story, agree the deliverables, and link each next step to a task.',
    task: task.name,
  }
  records.board.push({
    ...blankRecord(),
    name: 'BOARD-DEMO-1',
    modified: stamp(),
    project: p.name,
    company: p.company,
    title: 'Delivery & campaign planning',
    canvas: {
      cards: [
        note,
        {
          ...newCard('document', 1),
          title: 'Video script',
          text: 'Hook\nShow the problem.\n\nStory\nExplain the solution and demonstrate the result.\n\nCall to action\nInvite the viewer to get in touch.',
        },
        {
          ...newCard('table', 2),
          rows: [
            ['Deliverable', 'Owner', 'Status'],
            ['Customer story', 'Marketing', 'Draft'],
            ['Installation photos', 'Field team', 'To capture'],
          ],
        },
      ],
    },
  })
  records.post.push({
    ...blankRecord(),
    name: 'POST-DEMO-1',
    modified: stamp(),
    project: p.name,
    task: task.name,
    company: p.company,
    title: 'Behind the installation',
    platform: 'Instagram',
    status: 'Draft',
    caption: 'A closer look at the team and process behind a safer workspace.',
    script: 'Capture the team preparing, the installation details, and the final handover.',
  })
  return { version: 2, records, evidence: {}, drive: {} }
}
function read(): Store {
  const raw = localStorage.getItem(storage)
  if (raw) {
    const db: Store = JSON.parse(raw)
    if (db.version !== 2) {
      const core = readDB()
      for (const kind of ['allocation', 'checklist', 'board', 'post'] as const)
        for (const r of db.records[kind]) {
          if (!r.name.endsWith('-DEMO-1')) continue
          const task = core.tasks.find(
            (t) => t.name === (r.task || r.canvas.cards.find((c) => c.task)?.task),
          )
          if (task && r.project !== task.project) {
            r.project = task.project
            r.company = core.projects.find((p) => p.name === task.project)?.company || r.company
            r.modified = stamp()
          }
        }
      db.version = 2
      write(db)
    }
    return db
  }
  const db = initial()
  write(db)
  return db
}
function write(db: Store) {
  try {
    localStorage.setItem(storage, JSON.stringify(db))
  } catch {
    throw Error('Browser storage is full. Use a smaller photo or the installed Frappe app.')
  }
}
function normalized(r: Partial<OpRecord>): OpRecord {
  return { ...blankRecord(), ...r }
}
const remote = <T>(method: string, args: object = {}, mutation = false) =>
  call<T>(method, args, mutation, 'operations')
export const operations = {
  async load(
    start: string,
    end: string,
  ): Promise<{ resource: string; day: string; available: number; used: number }[]> {
    if (!isPreview)
      return remote('resource_load', { start, end, company: session.company || undefined })
    const db = read(),
      result = []
    for (const r of db.records.resource.filter(
      (r) => !session.company || r.company === session.company,
    ))
      for (let day = start; day <= end; day = addDays(day, 1))
        result.push({
          resource: r.name,
          day,
          available: capacity(r, day),
          used: workload(
            db.records.allocation.filter((a) => a.resource === r.name && a.allocation_date === day),
            db.records.appointment.filter(
              (a) => a.resource === r.name && a.start_local.slice(0, 10) === day,
            ),
          ),
        })
    return result
  },
  async list(
    kind: Kind,
    filters: { project?: string; task?: string; start?: string; end?: string } = {},
  ): Promise<OpRecord[]> {
    if (!isPreview)
      return (
        await remote<OpRecord[]>('list_records', {
          kind,
          ...filters,
          company: session.company || undefined,
        })
      ).map(normalized)
    return structuredClone(
      read()
        .records[kind].filter(
          (r) =>
            (!session.company || r.company === session.company) &&
            (!filters.project || r.project === filters.project) &&
            (!filters.task ||
              r.task === filters.task ||
              (kind === 'board' && r.canvas.cards.some((c) => c.task === filters.task))) &&
            (!filters.start ||
              (kind === 'allocation'
                ? r.allocation_date
                : kind === 'appointment'
                  ? r.start_local.slice(0, 10)
                  : filters.start) >= filters.start) &&
            (!filters.end ||
              (kind === 'allocation'
                ? r.allocation_date
                : kind === 'appointment'
                  ? r.start_local.slice(0, 10)
                  : filters.end) <= filters.end),
        )
        .map((r) => ({ ...r, task_title: readDB().tasks.find((t) => t.name === r.task)?.subject })),
    )
  },
  async get(kind: Kind, name: string): Promise<OpRecord> {
    if (!isPreview) return normalized(await remote('get_record', { kind, name }))
    const r = read().records[kind].find((r) => r.name === name)
    if (!r) throw Error('Record not found.')
    return structuredClone(r)
  },
  async save(kind: Kind, value: OpRecord): Promise<OpRecord> {
    if (!isPreview)
      return normalized(
        await remote(
          'save_record',
          { kind, data: value, name: value.name || null, modified: value.modified },
          true,
        ),
      )
    const db = read(),
      core = readDB(),
      r = JSON.parse(JSON.stringify(value)) as OpRecord,
      old = db.records[kind].find((x) => x.name === r.name)
    if (old && old.modified !== r.modified)
      throw Error('This record changed. Reload before saving.')
    if (old && old.project !== r.project) throw Error('The parent project cannot be changed.')
    if (!['resource', 'template'].includes(kind)) {
      const p = core.projects.find((p) => p.name === r.project)
      if (!p) throw Error('Choose a project.')
      r.company = p.company
      if (r.task && !core.tasks.some((t) => t.name === r.task && t.project === r.project))
        throw Error('The linked task must belong to this project.')
    }
    if (kind === 'resource') {
      if (!r.display_name.trim() || !r.company) throw Error('Enter the employee name and company.')
      new Intl.DateTimeFormat('en', { timeZone: r.timezone })
      const days = r.working_days.split(',').map(Number)
      if (
        !days.length ||
        new Set(days).size !== days.length ||
        days.some((d) => !Number.isInteger(d) || d < 0 || d > 6)
      )
        throw Error('Working days must be unique numbers from 0 (Monday) to 6 (Sunday).')
      const span =
        (Date.parse('2000-01-01T' + r.work_end) - Date.parse('2000-01-01T' + r.work_start)) /
        3600000
      if (
        !Number.isFinite(span) ||
        span <= 0 ||
        !Number.isFinite(Number(r.daily_hours)) ||
        r.daily_hours < 0 ||
        r.daily_hours > span
      )
        throw Error('Capacity must fit inside the working window.')
      if (
        new Set(r.exceptions.map((x) => x.day)).size !== r.exceptions.length ||
        r.exceptions.some(
          (x) => !x.day || !Number.isFinite(Number(x.hours)) || x.hours < 0 || x.hours > span,
        )
      )
        throw Error('Check availability override dates and hours.')
      if (
        db.records.resource.some(
          (x) =>
            x.name !== r.name &&
            ((r.user && x.user === r.user) || (r.employee_id && x.employee_id === r.employee_id)),
        )
      )
        throw Error('This user or employee already has a resource calendar.')
      if (
        old &&
        db.records.allocation.concat(db.records.appointment).some((a) => a.resource === r.name) &&
        ['company', 'user', 'employee_id', 'timezone'].some(
          (k) => r[k as keyof OpRecord] !== old[k as keyof OpRecord],
        )
      )
        throw Error('Identity and timezone cannot change after scheduling.')
    }
    if (kind === 'allocation' || kind === 'appointment') {
      if (old && ['Completed', 'Cancelled'].includes(old.status))
        throw Error('Final records are immutable. Create a new record.')
      const resource = db.records.resource.find((x) => x.name === r.resource)
      if (!resource || resource.company !== r.company)
        throw Error('Choose an employee from the project company.')
      const day = kind === 'allocation' ? r.allocation_date : r.start_local.slice(0, 10)
      const finishing =
        kind === 'appointment' &&
        old &&
        r.status === 'Completed' &&
        ['resource', 'start_local', 'end_local'].every(
          (k) => r[k as keyof OpRecord] === old[k as keyof OpRecord],
        )
      if (r.status !== 'Cancelled' && !finishing && capacity(resource, day) <= 0)
        throw Error('This employee is unavailable on that date. Add a calendar override first.')
      if (kind === 'allocation') {
        if (!r.task || !Number.isFinite(Number(r.hours)) || r.hours <= 0 || r.hours > 24)
          throw Error('Choose a task and planned hours between 0 and 24.')
        if (
          r.status !== 'Cancelled' &&
          db.records.allocation.some(
            (x) =>
              x.name !== r.name &&
              x.status !== 'Cancelled' &&
              x.resource === r.resource &&
              x.task === r.task &&
              x.allocation_date === day,
          )
        )
          throw Error('Edit the existing allocation for this employee, task and day.')
      } else if (r.status !== 'Cancelled') {
        if (
          !r.title.trim() ||
          r.end_local <= r.start_local ||
          r.end_local.slice(0, 10) !== day ||
          r.start_local.slice(11) < resource.work_start ||
          r.end_local.slice(11) > resource.work_end
        )
          throw Error('Choose a title and a time inside the employee’s working window, on one day.')
        r.timezone = resource.timezone
        r.start_utc = localUTC(r.start_local, r.timezone)
        r.end_utc = localUTC(r.end_local, r.timezone)
        if (
          db.records.appointment.some(
            (x) =>
              x.name !== r.name &&
              x.status !== 'Cancelled' &&
              x.resource === r.resource &&
              x.start_utc < r.end_utc &&
              x.end_utc > r.start_utc,
          )
        )
          throw Error('This employee already has an appointment in that time. Choose another slot.')
      }
    }
    if (['checklist', 'template'].includes(kind)) {
      if (!r.title.trim()) throw Error('Enter a title.')
      if (old?.status === 'Completed') {
        if (r.status !== 'In progress' || !r.reopen_reason.trim())
          throw Error('Reopen with a reason before editing.')
        if (
          JSON.stringify(old.items) !== JSON.stringify(r.items) ||
          old.task !== r.task ||
          old.title !== r.title
        )
          throw Error('Reopen first, then edit checklist content.')
      }
      validateItems(
        r.items,
        kind === 'checklist' && r.status === 'Completed',
        (db.evidence[r.name] || []).map((e) => e.item_key),
      )
    }
    if (kind === 'board') {
      if (!r.title.trim() || r.canvas.cards.length > 100)
        throw Error('Enter a title and use up to 100 cards.')
      for (const c of r.canvas.cards) {
        if (c.type === 'media') httpsURL(c.url)
        if (c.task && !core.tasks.some((t) => t.name === c.task && t.project === r.project))
          throw Error('Tagged tasks must belong to this project.')
      }
    }
    if (kind === 'post') {
      if (!r.title.trim()) throw Error('Enter a post title.')
      httpsURL(r.asset_url)
      httpsURL(r.published_url)
      if (r.status === 'Scheduled' && !r.publish_at) throw Error('Set a planned publishing time.')
      if (r.status === 'Published' && !r.published_url)
        throw Error('Add the published post’s link.')
    }
    r.name ||= crypto.randomUUID()
    r.modified = stamp()
    const index = db.records[kind].findIndex((x) => x.name === r.name)
    if (index < 0) db.records[kind].push(r)
    else db.records[kind][index] = r
    write(db)
    return structuredClone(r)
  },
  async evidence(checklist: string): Promise<Evidence[]> {
    return isPreview
      ? structuredClone(read().evidence[checklist] || [])
      : remote('evidence', { checklist })
  },
  async photo(
    kind: 'checklist' | 'board',
    record: OpRecord,
    file: File,
    item_key = '',
    caption = '',
    request_key = crypto.randomUUID(),
  ): Promise<{ file: string; url: string }> {
    if (!isPreview) {
      const form = new FormData()
      Object.entries({ kind, name: record.name, item_key, caption, request_key }).forEach(
        ([k, v]) => form.append(k, v),
      )
      form.append('file', file)
      const response = await fetch('/api/method/esafe_project_manager.operations.upload_photo', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'X-Frappe-CSRF-Token': window.esafeBoot?.csrfToken || '' },
        body: form,
      })
      const data = await response.json()
      if (!response.ok || data.exc) {
        let message = 'Photo upload failed.'
        try {
          message = JSON.parse(JSON.parse(data._server_messages)[0]).message.replace(/<[^>]*>/g, '')
        } catch {
          /* fallback */
        }
        throw Error(message)
      }
      return data.message
    }
    if (
      file.size > 8 * 1024 * 1024 ||
      !['image/jpeg', 'image/png', 'image/webp'].includes(file.type)
    )
      throw Error('Choose a JPEG, PNG or WebP photo up to 8 MB.')
    const image = await createImageBitmap(file)
    if (image.width * image.height > 20000000) {
      image.close()
      throw Error('Choose a photo up to 20 megapixels.')
    }
    const canvas = document.createElement('canvas'),
      scale = Math.min(1, 1600 / image.width, 1600 / image.height)
    canvas.width = image.width * scale
    canvas.height = image.height * scale
    canvas.getContext('2d')!.drawImage(image, 0, 0, canvas.width, canvas.height)
    image.close()
    const url = canvas.toDataURL('image/jpeg', 0.85),
      id = crypto.randomUUID(),
      db = read(),
      live = db.records[kind].find((r) => r.name === record.name)
    if (
      !live ||
      live.status === 'Completed' ||
      (kind === 'checklist' && !live.items.some((i) => i.item_key === item_key))
    )
      throw Error('Choose an editable saved item.')
    if (kind === 'checklist') {
      db.evidence[record.name] ||= []
      db.evidence[record.name]!.push({ name: id, file: id, url, item_key, caption })
      write(db)
    }
    return { file: id, url }
  },
  async drive(
    doctype: 'Project' | 'Task',
    name: string,
  ): Promise<{ url: string; modified: string; can_write: boolean }> {
    if (!isPreview) return remote('drive_link', { doctype, name })
    const db = read(),
      row = (doctype === 'Project' ? readDB().projects : readDB().tasks).find(
        (x) => x.name === name,
      )
    const key = doctype + ':' + name
    if (!db.drive[key] || db.drive[key]!.modified !== row?.modified) {
      db.drive[key] = { url: db.drive[key]?.url || '', modified: row?.modified || '' }
      write(db)
    }
    return { ...db.drive[key]!, can_write: true }
  },
  async saveDrive(doctype: 'Project' | 'Task', name: string, url: string, modified: string) {
    httpsURL(url, true)
    if (!isPreview) return remote('set_drive_link', { doctype, name, url, modified }, true)
    const current = await this.drive(doctype, name)
    if (current.modified !== modified) throw Error('The link changed. Reload before saving.')
    const db = read()
    db.drive[doctype + ':' + name] = { url, modified: stamp() }
    write(db)
    const core = readDB()
    const row = (doctype === 'Project' ? core.projects : core.tasks).find((x) => x.name === name)
    if (row) row.modified = db.drive[doctype + ':' + name]!.modified
    saveDB(core)
  },
}
