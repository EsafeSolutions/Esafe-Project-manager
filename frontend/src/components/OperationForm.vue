<script setup lang="ts">
import { ref, onMounted, watch, computed } from 'vue'
import { X } from '@lucide/vue'
import { api, session } from '../api'
import { operations } from '../operationsApi'
import { blankRecord, newItem, type Kind, type OpRecord } from '../operationsTypes'
import { today, addDays } from '../domain'
import type { Project, Task } from '../types'
const props = defineProps<{
    kind: Kind
    record?: OpRecord
    project?: string
    task?: string
    resource?: string
    day?: string
  }>(),
  emit = defineEmits<{ close: []; saved: [record: OpRecord] }>()
const dialog = ref<HTMLDialogElement>(),
  busy = ref(false),
  error = ref(''),
  projects = ref<Project[]>([]),
  tasks = ref<Task[]>([]),
  resources = ref<OpRecord[]>([]),
  templates = ref<OpRecord[]>([]),
  template = ref('')
const form = ref<OpRecord>(
  JSON.parse(
    JSON.stringify(
      props.record || {
        ...blankRecord(),
        company: session.company || session.boot?.companies[0]?.name || '',
        project: props.project || '',
        task: props.task || '',
        resource: props.resource || '',
        allocation_date: props.day || today(),
        publish_at: props.kind === 'post' && props.day ? props.day + 'T09:00' : '',
        start_local: (props.day || today()) + 'T09:00',
        end_local: (props.day || today()) + 'T10:00',
        status:
          props.kind === 'allocation'
            ? 'Planned'
            : props.kind === 'appointment'
              ? 'Scheduled'
              : 'Draft',
        items: [newItem()],
      },
    ),
  ),
)
const label = computed(
  () =>
    ({
      resource: 'Employee calendar',
      allocation: 'Work allocation',
      appointment: 'Appointment',
      checklist: 'Checklist',
      template: 'Checklist template',
      board: 'Planning board',
      post: 'Social post',
    })[props.kind],
)
const selectedResource = computed(() => resources.value.find((r) => r.name === form.value.resource))
const company = computed(
  () => projects.value.find((p) => p.name === form.value.project)?.company || form.value.company,
)
async function taskList() {
  try {
    tasks.value = form.value.project ? (await api.detail(form.value.project)).tasks : []
  } catch (e) {
    error.value = (e as Error).message
  }
}
watch(
  () => form.value.project,
  () => {
    if (!tasks.value.some((t) => t.name === form.value.task && t.project === form.value.project))
      form.value.task = ''
    void taskList()
  },
)
function applyTemplate() {
  const t = templates.value.find((t) => t.name === template.value)
  if (t) {
    form.value.title = t.title
    form.value.items = t.items.map((i) => ({
      ...i,
      item_key: crypto.randomUUID(),
      result: 'Pending',
      notes: '',
    }))
  }
}
async function submit() {
  busy.value = true
  error.value = ''
  try {
    const r = await operations.save(props.kind, form.value)
    emit('saved', r)
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
onMounted(async () => {
  dialog.value?.showModal()
  try {
    ;[projects.value, resources.value, templates.value] = await Promise.all([
      api.projects(),
      operations.list('resource'),
      operations.list('template'),
    ])
    if (!form.value.project && !['resource', 'template'].includes(props.kind))
      form.value.project = projects.value[0]?.name || ''
    await taskList()
  } catch (e) {
    error.value = (e as Error).message
  }
})
</script>
<template>
  <dialog ref="dialog" class="modal operation-modal" @cancel.prevent="!busy && emit('close')">
    <form @submit.prevent="submit">
      <header class="dialog-heading">
        <h2>{{ record ? 'Edit' : 'New' }} {{ label.toLowerCase() }}</h2>
        <button
          class="icon-button"
          type="button"
          aria-label="Close form"
          :disabled="busy"
          @click="emit('close')"
        >
          <X :size="20" />
        </button>
      </header>
      <div v-if="error" class="error-box" role="alert">{{ error }}</div>
      <template v-if="kind === 'resource'">
        <label
          >Employee name<input v-model="form.display_name" required maxlength="140" autofocus
        /></label>
        <div class="form-grid">
          <label
            >Company<select v-model="form.company" required>
              <option v-for="c in session.boot?.companies" :key="c.name">{{ c.name }}</option>
            </select></label
          ><label
            >System user<select v-model="form.user">
              <option value="">No login</option>
              <option v-for="u in session.boot?.users" :key="u.name" :value="u.name">
                {{ u.full_name }}
              </option>
            </select></label
          ><label
            >Employee ID (optional)<input
              v-model="form.employee_id"
              placeholder="Existing ERPNext Employee ID" /></label
          ><label>Department<input v-model="form.department" /></label
          ><label
            >IANA timezone<input
              v-model="form.timezone"
              required
              placeholder="Asia/Colombo" /></label
          ><label
            >Daily capacity (hours)<input
              v-model.number="form.daily_hours"
              type="number"
              min="0"
              max="24"
              step="0.25"
              required /></label
          ><label
            >Working days (Monday = 0)<input
              v-model="form.working_days"
              required
              placeholder="0,1,2,3,4" /></label
          ><label
            >Calendar status<select v-model="form.enabled">
              <option :value="1">Active</option>
              <option :value="0">Inactive</option>
            </select></label
          ><label>Work starts<input v-model="form.work_start" type="time" required /></label
          ><label>Work ends<input v-model="form.work_end" type="time" required /></label>
        </div>
        <h3>Date overrides</h3>
        <p class="helper-text">
          Set 0 hours for leave or a holiday. Dates use this employee’s timezone. Existing
          appointments stay on the calendar.
        </p>
        <div v-for="(e, i) in form.exceptions" :key="i" class="override-row">
          <label>Date<input v-model="e.day" type="date" required /></label
          ><label
            >Capacity (hours)<input
              v-model.number="e.hours"
              type="number"
              min="0"
              max="24"
              step="0.25"
              required /></label
          ><button type="button" class="button" @click="form.exceptions.splice(i, 1)">
            Remove
          </button>
        </div>
        <button
          class="button"
          type="button"
          @click="form.exceptions.push({ day: today(), hours: 0 })"
        >
          Add override
        </button>
      </template>
      <template v-else>
        <label v-if="kind === 'template'"
          >Company<select v-model="form.company" required>
            <option v-for="c in session.boot?.companies" :key="c.name">{{ c.name }}</option>
          </select></label
        >
        <template v-else
          ><label
            >Project<select v-model="form.project" required :disabled="!!record">
              <option value="">Choose a project</option>
              <option v-for="p in projects" :key="p.name" :value="p.name">
                {{ p.project_name }}
              </option>
            </select></label
          ><label
            >Linked task {{ kind === 'allocation' ? '' : '(optional)'
            }}<select v-model="form.task" :required="kind === 'allocation'">
              <option value="">
                {{ kind === 'allocation' ? 'Choose a task' : 'Project level' }}
              </option>
              <option v-for="t in tasks" :key="t.name" :value="t.name">{{ t.subject }}</option>
            </select></label
          ></template
        >
        <label v-if="kind === 'checklist' && !record"
          >Start from template<select v-model="template" @change="applyTemplate">
            <option value="">Blank checklist</option>
            <option
              v-for="t in templates.filter((t) => t.company === company)"
              :key="t.name"
              :value="t.name"
            >
              {{ t.title }}
            </option>
          </select></label
        >
        <label v-if="kind !== 'allocation'"
          >Title<input v-model="form.title" maxlength="200" required
        /></label>
        <template v-if="kind === 'allocation' || kind === 'appointment'"
          ><label
            >Employee<select v-model="form.resource" required>
              <option value="">Choose an employee</option>
              <option
                v-for="r in resources.filter(
                  (r) => r.company === company && (r.enabled || r.name === form.resource),
                )"
                :key="r.name"
                :value="r.name"
              >
                {{ r.display_name }}
              </option>
            </select></label
          >
          <p v-if="selectedResource" class="helper-text">
            {{ selectedResource.timezone }} · {{ selectedResource.work_start }}–{{
              selectedResource.work_end
            }}
            · {{ selectedResource.daily_hours }}h/day
          </p>
          <div v-if="kind === 'allocation'" class="form-grid">
            <label>Date<input v-model="form.allocation_date" type="date" required /></label
            ><label
              >Planned hours<input
                v-model.number="form.hours"
                type="number"
                min="0.25"
                max="24"
                step="0.25"
                required
            /></label>
          </div>
          <div v-else class="form-grid">
            <label
              >Start (employee local time)<input
                v-model="form.start_local"
                type="datetime-local"
                required /></label
            ><label
              >End (employee local time)<input
                v-model="form.end_local"
                type="datetime-local"
                required
            /></label>
          </div>
          <label>Notes<textarea v-model="form.notes" rows="3" maxlength="4000" /></label>
          <p class="helper-text">
            {{
              kind === 'allocation'
                ? 'Allocations can exceed capacity; the workload view highlights the excess.'
                : 'Bookings reserve this employee’s time and cannot overlap.'
            }}
          </p>
        </template>
        <template v-if="kind === 'checklist' || kind === 'template'"
          ><div v-for="(item, i) in form.items" :key="item.item_key" class="template-item">
            <label>Item {{ i + 1 }}<input v-model="item.label" required maxlength="200" /></label>
            <div class="inline-actions">
              <label class="check-label"
                ><input
                  v-model="item.required"
                  type="checkbox"
                  :true-value="1"
                  :false-value="0"
                />Required</label
              ><label class="check-label"
                ><input
                  v-model="item.photo_required"
                  type="checkbox"
                  :true-value="1"
                  :false-value="0"
                />Photo evidence</label
              ><button type="button" class="text-button" @click="form.items.splice(i, 1)">
                Remove
              </button>
            </div>
          </div>
          <button
            type="button"
            class="button"
            :disabled="form.items.length >= 100"
            @click="form.items.push(newItem())"
          >
            Add item
          </button></template
        >
        <template v-if="kind === 'post'"
          ><div class="form-grid">
            <label
              >Channel<select v-model="form.platform">
                <option
                  v-for="p in ['Instagram', 'Facebook', 'LinkedIn', 'TikTok', 'YouTube', 'X', 'Google Business']"
                  :key="p"
                >
                  {{ p }}
                </option>
              </select></label
            ><label
              >Workflow status<select v-model="form.status">
                <option>Draft</option>
                <option>Ready</option>
                <option>Scheduled</option>
                <option>Published</option>
              </select></label
            >
          </div>
          <label
            >Planned publishing time (UTC)<input
              v-model="form.publish_at"
              type="datetime-local"
              :required="form.status === 'Scheduled'" /></label
          ><label>Caption<textarea v-model="form.caption" rows="4" maxlength="10000" /></label
          ><label
            >Script / shot list<textarea v-model="form.script" rows="6" maxlength="30000" /></label
          ><label
            >Creative assets link<input
              v-model="form.asset_url"
              type="url"
              placeholder="https://drive.google.com/…" /></label
          ><label
            >Published post link<input
              v-model="form.published_url"
              type="url"
              :required="form.status === 'Published'"
          /></label>
          <p class="helper-text">
            Publishing times organize your plan. Post to the social platform manually, then record
            its link here.
          </p></template
        >
      </template>
      <footer class="dialog-actions">
        <button type="button" class="button" :disabled="busy" @click="emit('close')">Cancel</button
        ><button class="button primary" :disabled="busy">
          {{ busy ? 'Saving…' : 'Save ' + label.toLowerCase() }}
        </button>
      </footer>
    </form>
  </dialog>
</template>
