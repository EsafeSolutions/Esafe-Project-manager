<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { CircleCheck, Search } from '@lucide/vue'
import { api, isPreview } from '../api'
import type { Task, Project } from '../types'
import { dateLabel, statusLabel, today } from '../domain'
import TaskDrawer from '../components/TaskDrawer.vue'
import CalendarTools from '../components/CalendarTools.vue'
const tasks = ref<Task[]>([]),
  selected = ref<Task>(),
  error = ref(''),
  loading = ref(true),
  query = ref(''),
  includeDone = ref(true),
  scope = ref<'mine' | 'all'>('all'),
  calendarSelection = ref<string[]>([]),
  project = ref(''),
  projects = ref<Project[]>([]),
  start = ref(0),
  hasMore = ref(false),
  nativeAssignments = ref(true)
let request = 0
async function load() {
  const current = ++request
  loading.value = true
  error.value = ''
  try {
    const result = await api.listTasks({
      scope: scope.value,
      project: project.value || undefined,
      search: query.value.trim(),
      include_completed: Number(includeDone.value),
      start: start.value,
      page_length: 100,
    })
    if (current !== request) return
    tasks.value = result.tasks
    hasMore.value = result.has_more
    nativeAssignments.value = result.native_assignments_available
  } catch (e) {
    if (current !== request) return
    tasks.value = []
    error.value = (e as Error).message
  } finally {
    if (current === request) loading.value = false
  }
}
function applyFilters() {
  calendarSelection.value = []
  start.value = 0
  void load()
}
function selectScope(next: 'mine' | 'all') {
  scope.value = next
  applyFilters()
}
function page(delta: number) {
  calendarSelection.value = []
  start.value = Math.max(0, start.value + delta)
  void load()
}
async function saved() {
  calendarSelection.value = []
  selected.value = undefined
  await load()
}
function selectPage(event: Event) {
  calendarSelection.value = (event.target as HTMLInputElement).checked
    ? tasks.value.slice(0, 50).map((task) => task.name)
    : []
}
onMounted(() => {
  void load()
  void api
    .projects()
    .then((rows) => (projects.value = rows))
    .catch(() => {
      /* Task access does not require Project list access. */
    })
})
</script>
<template>
  <div class="page tasks-page">
    <div class="page-heading">
      <div>
        <h1>{{ scope === 'mine' ? 'My Tasks' : 'All accessible tasks' }}</h1>
        <p>
          {{
            scope === 'mine'
              ? 'Your ERPNext assignments and ESAFE accountable work.'
              : 'Existing ERPNext tasks available to your account, including tasks without a project.'
          }}
        </p>
      </div>
    </div>
    <CalendarTools :tasks="calendarSelection" />
    <div class="tabs" role="tablist" aria-label="Task scope">
      <button
        role="tab"
        :aria-selected="scope === 'mine'"
        :class="{ active: scope === 'mine' }"
        @click="selectScope('mine')"
      >
        My Tasks</button
      ><button
        role="tab"
        :aria-selected="scope === 'all'"
        :class="{ active: scope === 'all' }"
        @click="selectScope('all')"
      >
        All accessible tasks
      </button>
    </div>
    <form class="view-toolbar" @submit.prevent="applyFilters">
      <label class="search-field"
        ><Search :size="17" /><input
          v-model="query"
          aria-label="Search tasks"
          placeholder="Find a task…"
          maxlength="200" /></label
      ><button class="button" type="submit" :disabled="loading">Search</button
      ><select v-model="project" aria-label="Filter tasks by project" @change="applyFilters">
        <option value="">All projects and standalone tasks</option>
        <option v-for="p in projects" :key="p.name" :value="p.name">
          {{ p.project_name }}
        </option></select
      ><label class="checkbox-label"
        ><input type="checkbox" v-model="includeDone" @change="applyFilters" />Include
        completed</label
      >
    </form>
    <div v-if="error" class="error-box" role="alert">
      {{ error }}<button class="button" @click="load">Retry</button>
    </div>
    <div v-if="loading" class="loading-state">Loading your tasks…</div>
    <div v-else-if="!error && !tasks.length" class="empty-state">
      <CircleCheck :size="34" />
      <h3>No tasks match this view</h3>
      <p>
        {{
          scope === 'mine'
            ? 'Use All accessible tasks to find existing work that is not assigned to you.'
            : 'Try another project or search, or include completed tasks.'
        }}
      </p>
      <button v-if="scope === 'mine'" class="button" @click="selectScope('all')">
        Show all accessible tasks
      </button>
    </div>
    <div v-else-if="!error" class="table-wrap">
      <table class="task-table">
        <thead>
          <tr>
            <th class="task-select">
              <input
                type="checkbox"
                aria-label="Select first 50 tasks on this page"
                :checked="!!tasks.length && calendarSelection.length === Math.min(50, tasks.length)"
                @change="selectPage"
              />
            </th>
            <th>Task</th>
            <th>Due date</th>
            <th>Status</th>
            <th>Effort</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="task in tasks" :key="task.name">
            <td class="task-select">
              <input
                type="checkbox"
                v-model="calendarSelection"
                :value="task.name"
                :disabled="calendarSelection.length >= 50 && !calendarSelection.includes(task.name)"
                :aria-label="'Select task: ' + task.subject"
              />
            </td>
            <td>
              <button class="task-link" @click="selected = task">
                <CircleCheck :size="18" /><span>{{ task.subject }}</span></button
              ><router-link
                v-if="task.project"
                :to="`/projects/${task.project}`"
                class="task-project-link"
                >Open project</router-link
              >
              <a
                v-else-if="!isPreview"
                class="task-project-link"
                :href="'/app/task/' + encodeURIComponent(task.name)"
                target="_blank"
                rel="noopener noreferrer"
                >Standalone task · open in ERPNext ↗</a
              ><small v-else class="muted">Standalone task</small>
            </td>
            <td
              :class="{
                overdue:
                  task.exp_end_date && task.exp_end_date < today() && task.status !== 'Completed',
              }"
            >
              {{ dateLabel(task.exp_end_date) }}
            </td>
            <td>{{ statusLabel[task.status] }}</td>
            <td>{{ task.expected_time }}h</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="inline-actions" style="margin-top: 20px">
      <button class="button" :disabled="loading || !start" @click="page(-100)">
        Previous tasks</button
      ><span class="small muted"
        >Page {{ Math.floor(start / 100) + 1 }} · {{ tasks.length }} tasks</span
      ><button class="button" :disabled="loading || !hasMore" @click="page(100)">Next tasks</button>
    </div>
    <p class="muted small list-footnote">
      {{
        scope === 'mine'
          ? 'Includes native ERPNext assignments and the ESAFE accountable owner.'
          : 'ERPNext read permissions control this list.'
      }}
    </p>
    <p v-if="scope === 'mine' && !nativeAssignments" class="helper-text">
      Native assignment records are unavailable to this account. Showing ESAFE ownership matches;
      All accessible tasks still uses your Task permissions.
    </p>
    <TaskDrawer
      v-if="selected"
      :key="selected.name"
      :project="selected.project"
      :task="selected"
      @close="selected = undefined"
      @saved="saved"
    />
  </div>
</template>
