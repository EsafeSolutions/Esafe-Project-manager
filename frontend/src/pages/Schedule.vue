<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Plus, ChevronLeft, ChevronRight, CalendarDays, Users, Clock3 } from '@lucide/vue'
import { operations } from '../operationsApi'
import { api, session } from '../api'
import { today, addDays, dateLabel } from '../domain'
import type { Kind, OpRecord } from '../operationsTypes'
import type { Project, Task } from '../types'
import OperationForm from '../components/OperationForm.vue'
const route = useRoute(),
  tab = ref(route.path === '/appointments' ? 'Appointments' : 'Schedule'),
  start = ref(today()),
  range = ref(7),
  resources = ref<OpRecord[]>([]),
  allocations = ref<OpRecord[]>([]),
  appointments = ref<OpRecord[]>([]),
  projects = ref<Project[]>([]),
  tasks = ref<Task[]>([]),
  project = ref(String(route.query.project || '')),
  loading = ref(true),
  error = ref(''),
  busy = ref(false),
  form = ref<{ kind: Kind; record?: OpRecord; resource?: string; day?: string }>()
const days = computed(() => Array.from({ length: range.value }, (_, i) => addDays(start.value, i))),
  end = computed(() => days.value.at(-1)!),
  manager = computed(
    () => session.boot?.can_manage_resources ?? session.boot?.can_manage_settings ?? false,
  )
const loads = ref<{ resource: string; day: string; available: number; used: number }[]>([])
const visibleResources = computed(() =>
  resources.value.filter(
    (r) =>
      r.enabled ||
      allocations.value.some((a) => a.resource === r.name) ||
      appointments.value.some((a) => a.resource === r.name),
  ),
)
const title = (id: string) =>
  tasks.value.find((t) => t.name === id)?.subject ||
  allocations.value.find((a) => a.task === id)?.task_title ||
  appointments.value.find((a) => a.task === id)?.task_title ||
  id
const projectTitle = (id: string) => projects.value.find((p) => p.name === id)?.project_name || id
const owner = (id: string) => resources.value.find((r) => r.name === id)?.display_name || id
const daily = (r: OpRecord, d: string) =>
  loads.value.find((a) => a.resource === r.name && a.day === d) || { available: 0, used: 0 }
const totals = (r: OpRecord) =>
  days.value.reduce(
    (sum, d) => {
      const a = daily(r, d)
      return { available: sum.available + a.available, used: sum.used + a.used }
    },
    { available: 0, used: 0 },
  )
const totalAvailable = computed(() =>
    visibleResources.value.reduce((sum, r) => sum + totals(r).available, 0),
  ),
  totalUsed = computed(() => visibleResources.value.reduce((sum, r) => sum + totals(r).used, 0)),
  overloaded = computed(
    () =>
      visibleResources.value.filter((r) =>
        days.value.some((d) => daily(r, d).used > daily(r, d).available),
      ).length,
  )
async function load() {
  loading.value = true
  error.value = ''
  try {
    ;[resources.value, allocations.value, appointments.value, projects.value, loads.value] =
      await Promise.all([
        operations.list('resource'),
        operations.list('allocation', {
          project: project.value || undefined,
          task: typeof route.query.task === 'string' ? route.query.task : undefined,
          start: start.value,
          end: end.value,
        }),
        operations.list('appointment', {
          project: project.value || undefined,
          task: typeof route.query.task === 'string' ? route.query.task : undefined,
          start: start.value,
          end: end.value,
        }),
        api.projects(),
        operations.load(start.value, end.value),
      ])
    tasks.value = project.value ? (await api.detail(project.value)).tasks : []
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    loading.value = false
  }
}
async function status(a: OpRecord, kind: 'allocation' | 'appointment', value: string) {
  busy.value = true
  try {
    await operations.save(kind, { ...a, status: value })
    await load()
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
async function saved() {
  form.value = undefined
  await load()
}
watch([start, range, project], load)
watch(
  () => route.path,
  () => {
    if (route.path === '/appointments') tab.value = 'Appointments'
  },
)
onMounted(load)
</script>
<template>
  <div class="page operations-page">
    <div class="page-heading">
      <div>
        <div class="eyebrow">PEOPLE & DELIVERY</div>
        <h1>{{ tab === 'Appointments' ? 'Appointments' : 'Team schedule' }}</h1>
        <p>A clear plan for everyone’s time, with room to do the work.</p>
      </div>
      <div class="inline-actions">
        <button v-if="manager" class="button" @click="form = { kind: 'resource' }">
          <Users :size="17" />Add employee</button
        ><button
          class="button primary"
          @click="form = { kind: tab === 'Appointments' ? 'appointment' : 'allocation' }"
        >
          <Plus :size="18" />{{ tab === 'Appointments' ? 'Book appointment' : 'Allocate work' }}
        </button>
      </div>
    </div>
    <div class="ops-stats">
      <div>
        <span class="stat-icon"><Clock3 :size="21" /></span
        ><span
          ><strong>{{ totalUsed.toFixed(1) }}<small>h</small></strong
          ><small>Planned workload</small></span
        >
      </div>
      <div>
        <span class="stat-icon"><CalendarDays :size="21" /></span
        ><span
          ><strong>{{ totalAvailable.toFixed(1) }}<small>h</small></strong
          ><small>Available capacity</small></span
        >
      </div>
      <div>
        <span class="stat-icon"><Users :size="21" /></span
        ><span
          ><strong>{{ overloaded }}</strong
          ><small>Employees over capacity</small></span
        >
      </div>
    </div>
    <div class="ops-toolbar">
      <div class="tabs">
        <button
          v-for="t in ['Schedule', 'Workload', 'Appointments', 'Employees']"
          :key="t"
          :class="{ active: tab === t }"
          @click="tab = t"
        >
          {{ t }}
        </button>
      </div>
      <div class="inline-actions">
        <select v-model="project" aria-label="Filter project">
          <option value="">All permitted projects</option>
          <option v-for="p in projects" :key="p.name" :value="p.name">
            {{ p.project_name }}
          </option></select
        ><button
          class="icon-button"
          aria-label="Previous period"
          @click="start = addDays(start, -range)"
        >
          <ChevronLeft :size="18" /></button
        ><input v-model="start" type="date" aria-label="Period start" /><button
          class="icon-button"
          aria-label="Next period"
          @click="start = addDays(start, range)"
        >
          <ChevronRight :size="18" /></button
        ><select v-model="range" aria-label="Visible days">
          <option :value="7">7 days</option>
          <option :value="28">28 days</option>
        </select>
      </div>
    </div>
    <p class="helper-text">
      Dates and booking times follow each employee’s timezone. Capacity includes date overrides. For
      each task and day, workload counts the greater of allocation hours or appointment hours.
    </p>
    <p v-if="project" class="scope-note">
      Totals include all company work. Cards show permitted projects only; the project filter
      changes cards, not capacity totals.
    </p>
    <div v-if="error" class="error-box" role="alert">
      {{ error }} <button class="button" @click="load">Reload</button>
    </div>
    <div v-if="loading" class="loading-state">Loading team calendar…</div>
    <template v-else>
      <div v-if="tab === 'Schedule'" class="schedule-scroll">
        <table class="schedule-grid">
          <thead>
            <tr>
              <th>
                Employee <small>{{ visibleResources.length }} calendars</small>
              </th>
              <th v-for="d in days" :key="d" :class="{ today: d === today() }">
                {{ new Date(d + 'T12:00').toLocaleDateString(undefined, { weekday: 'short' })
                }}<strong>{{ dateLabel(d) }}</strong>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in visibleResources" :key="r.name">
              <th>
                <span class="resource-avatar">{{
                  r.display_name.slice(0, 2).toUpperCase()
                }}</span><strong>{{ r.display_name }}</strong
                ><small>{{ r.department || 'Team member' }} · {{ r.timezone }}</small>
              </th>
              <td
                v-for="d in days"
                :key="d"
                :class="{
                  over: daily(r, d).used > daily(r, d).available,
                  unavailable: !daily(r, d).available,
                }"
              >
                <span class="capacity-line"
                  >{{ daily(r, d).used.toFixed(1) }} / {{ daily(r, d).available }}h</span
                ><button
                  v-for="a in allocations.filter(
                    (a) =>
                      a.resource === r.name && a.allocation_date === d && a.status !== 'Cancelled',
                  )"
                  :key="a.name"
                  class="allocation-chip"
                  @click="form = { kind: 'allocation', record: a }"
                >
                  <span>{{ title(a.task) }}</span><strong>{{ a.hours }}h planned</strong></button
                ><button
                  v-for="a in appointments.filter(
                    (a) =>
                      a.resource === r.name &&
                      a.start_local.slice(0, 10) === d &&
                      a.status !== 'Cancelled',
                  )"
                  :key="a.name"
                  class="booking-chip"
                  @click="form = { kind: 'appointment', record: a }"
                >
                  {{ a.start_local.slice(11, 16) }} · {{ a.title }}</button
                ><button
                  v-if="daily(r, d).available"
                  class="add-slot"
                  :aria-label="'Allocate ' + r.display_name + ' on ' + d"
                  @click="form = { kind: 'allocation', resource: r.name, day: d }"
                >
                  + Allocate</button
                ><span v-else class="small muted">Unavailable</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="tab === 'Workload'" class="workload-list">
        <article v-for="r in visibleResources" :key="r.name" class="workload-row">
          <div>
            <h3>{{ r.display_name }}</h3>
            <p>{{ r.department || 'Team' }} · {{ r.timezone }}</p>
          </div>
          <div>
            <div class="workload-meter">
              <span
                :class="{ over: totals(r).used > totals(r).available }"
                :style="{
                  width:
                    Math.min(100, (totals(r).used / Math.max(1, totals(r).available)) * 100) + '%',
                }"
              />
            </div>
            <p>{{ totals(r).used.toFixed(1) }}h planned / {{ totals(r).available }}h available</p>
          </div>
          <strong :class="{ 'over-text': totals(r).used > totals(r).available }">{{
            totals(r).available
              ? Math.round((totals(r).used / totals(r).available) * 100) + '%'
              : totals(r).used
                ? 'Over capacity'
                : 'Unavailable'
          }}</strong>
        </article>
        <p class="helper-text">
          Overload is also checked per day in the schedule. Allocations plan effort without changing
          a task’s accountable owner or expected dates.
        </p>
        <template v-if="project"
          ><h3>Tasks without an allocation in this period</h3>
          <div
            v-for="t in tasks.filter(
              (t) =>
                !['Completed', 'Cancelled', 'Template'].includes(t.status) &&
                !allocations.some((a) => a.task === t.name && a.status !== 'Cancelled'),
            )"
            :key="t.name"
            class="unallocated-row"
          >
            <router-link :to="{ path: '/projects/' + t.project, query: { task: t.name } }">{{
              t.subject
            }}</router-link><span>{{ t.expected_time }}h estimated</span
            ><button class="button" @click="form = { kind: 'allocation' }">Allocate</button>
          </div></template
        >
        <p v-else class="helper-text">Choose a project to see its tasks without allocations.</p>
      </div>
      <div v-if="tab === 'Appointments'" class="appointment-list">
        <article
          v-for="a in [...appointments].sort((a, b) => a.start_local.localeCompare(b.start_local))"
          :key="a.name"
          class="appointment-card"
        >
          <div class="appointment-date">
            <strong>{{ dateLabel(a.start_local.slice(0, 10)) }}</strong><span
              >{{ a.start_local.slice(11, 16) }}–{{ a.end_local.slice(11, 16) }}</span
            >
          </div>
          <div>
            <h3>{{ a.title }}</h3>
            <p>
              {{ owner(a.resource) }} · {{ a.timezone }}
              <span class="status-badge neutral">{{ a.status }}</span>
            </p>
            <router-link
              :to="{ path: '/projects/' + a.project, query: a.task ? { task: a.task } : {} }"
              >{{ projectTitle(a.project) }}{{ a.task ? ' · ' + title(a.task) : '' }} ↗</router-link
            >
          </div>
          <div v-if="a.can_write && a.status === 'Scheduled'" class="inline-actions">
            <button class="button" @click="form = { kind: 'appointment', record: a }">
              Reschedule</button
            ><button class="button" :disabled="busy" @click="status(a, 'appointment', 'Completed')">
              Complete</button
            ><button
              class="text-button"
              :disabled="busy"
              @click="status(a, 'appointment', 'Cancelled')"
            >
              Cancel booking
            </button>
          </div>
        </article>
        <div v-if="!appointments.length" class="ops-empty">
          <CalendarDays :size="35" />
          <h3>No appointments in this period</h3>
          <p>Book a site visit, review, or customer meeting.</p>
          <button class="button primary" @click="form = { kind: 'appointment' }">
            Book appointment
          </button>
        </div>
      </div>
      <div v-if="tab === 'Employees'" class="resource-cards">
        <article v-for="r in resources" :key="r.name" class="resource-card">
          <span class="resource-avatar">{{ r.display_name.slice(0, 2).toUpperCase() }}</span>
          <h3>{{ r.display_name }}</h3>
          <p>{{ r.department || 'Team member' }} · {{ r.company }}</p>
          <span class="status-badge" :class="r.enabled ? 'success' : 'neutral'">{{
            r.enabled ? 'Active' : 'Inactive'
          }}</span>
          <dl>
            <dt>Timezone</dt>
            <dd>{{ r.timezone }}</dd>
            <dt>Work window</dt>
            <dd>{{ r.work_start }}–{{ r.work_end }}</dd>
            <dt>Daily capacity</dt>
            <dd>{{ r.daily_hours }} hours</dd>
            <dt>Date overrides</dt>
            <dd>{{ r.exceptions.length }}</dd>
          </dl>
          <button v-if="r.can_write" class="button" @click="form = { kind: 'resource', record: r }">
            Edit availability
          </button>
        </article>
      </div>
      <div v-if="!resources.length" class="ops-empty">
        <Users :size="34" />
        <h3>Start with your team</h3>
        <p>A manager can add employee calendars with work hours and days off.</p>
      </div>
      <section v-if="tab === 'Schedule' && allocations.length" class="allocation-register">
        <h3>Allocation register</h3>
        <div v-for="a in allocations" :key="a.name" class="unallocated-row">
          <router-link :to="{ path: '/projects/' + a.project, query: { task: a.task } }">{{
            title(a.task)
          }}</router-link><span
            >{{ owner(a.resource) }} · {{ dateLabel(a.allocation_date) }} · {{ a.hours }}h ·
            {{ a.status }}</span
          ><button
            v-if="a.status === 'Planned' && a.can_write"
            class="text-button"
            :disabled="busy"
            @click="status(a, 'allocation', 'Cancelled')"
          >
            Cancel allocation
          </button>
        </div>
      </section> </template
    ><OperationForm
      v-if="form"
      v-bind="form"
      :project="project || undefined"
      :task="typeof route.query.task === 'string' ? route.query.task : undefined"
      @close="form = undefined"
      @saved="saved"
    />
  </div>
</template>
