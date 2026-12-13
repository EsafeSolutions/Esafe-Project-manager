<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowLeft,
  Plus,
  List,
  Columns3,
  Circle,
  CircleCheck,
  Search,
  ArrowUpRight,
} from '@lucide/vue'
import { api, isPreview, session } from '../api'
import { dateLabel, statuses, statusLabel } from '../domain'
import type { Project, Task } from '../types'
import TaskDrawer from '../components/TaskDrawer.vue'
import HandoverLinks from '../components/HandoverLinks.vue'
import WorkspaceLinks from '../components/WorkspaceLinks.vue'
const route = useRoute(),
  router = useRouter(),
  project = ref<Project>(),
  tasks = ref<Task[]>([]),
  loading = ref(true),
  error = ref(''),
  view = ref('List'),
  query = ref(''),
  drawer = ref(false),
  selected = ref<Task>(),
  busy = ref(false),
  canWrite = ref(false)
const filtered = computed(() =>
  tasks.value.filter((t) =>
    `${t.subject} ${t.esafe_section}`.toLowerCase().includes(query.value.toLowerCase()),
  ),
)
const sections = computed(() => [
  ...new Set(filtered.value.map((t) => t.esafe_section || 'Delivery')),
])
const done = computed(() => tasks.value.filter((t) => t.status === 'Completed').length)
const owner = (id: string | null) =>
  session.boot?.users.find((u) => u.name === id)?.full_name || id?.split('@')[0] || 'Unassigned'
async function load() {
  loading.value = true
  error.value = ''
  try {
    const result = await api.detail(String(route.params.id))
    project.value = result.project
    tasks.value = result.tasks
    canWrite.value = result.can_write
    if (typeof route.query.task === 'string') {
      const task = tasks.value.find((t) => t.name === route.query.task)
      if (task) edit(task)
    }
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    loading.value = false
  }
}
function edit(task?: Task) {
  selected.value = task
  drawer.value = true
}
async function saveProject(event: Event, field: 'status' | 'esafe_health') {
  if (!project.value) return
  busy.value = true
  error.value = ''
  try {
    const value = (event.target as HTMLSelectElement).value
    project.value = await api.updateProject(
      project.value,
      field === 'status' ? (value as Project['status']) : project.value.status,
      field === 'esafe_health' ? (value as Project['esafe_health']) : project.value.esafe_health,
    )
  } catch (e) {
    const message = (e as Error).message
    await load()
    error.value = message
  } finally {
    busy.value = false
  }
}
async function saved() {
  await closeDrawer()
  await load()
}
async function closeDrawer() {
  drawer.value = false
  selected.value = undefined
  if (route.query.task)
    await router.replace({ path: route.path, query: { ...route.query, task: undefined } })
}
onMounted(load)
watch(() => route.params.id, load)
watch(
  () => route.query.task,
  (name) => {
    const task = tasks.value.find((t) => t.name === name)
    if (task) edit(task)
  },
)
</script>
<template>
  <div class="page">
    <router-link class="back-link" to="/projects"><ArrowLeft :size="16" />All projects</router-link>
    <div v-if="loading" class="loading-state" role="status">Loading project…</div>
    <div v-if="error" class="error-box" role="alert">
      {{ error }}<button class="button" @click="load">Reload</button>
    </div>
    <template v-if="project && !loading"
      ><div class="page-heading detail-heading">
        <div>
          <h1>{{ project.project_name }}</h1>
          <p>
            {{ project.customer || 'Internal project' }} <span class="dot-divider">·</span>
            {{ project.company }}
          </p>
        </div>
        <button
          v-if="canWrite && session.boot?.can_create_task"
          class="button primary"
          @click="edit()"
        >
          <Plus :size="18" />Add task
        </button>
      </div>
      <WorkspaceLinks
        :key="project.name"
        :project="project.name"
        @updated="project.modified = $event"
      />
      <div class="project-summary">
        <div>
          <span class="muted small">Project health</span
          ><select
            :value="project.esafe_health || 'Planning'"
            :disabled="busy || !canWrite"
            aria-label="Project health"
            @change="saveProject($event, 'esafe_health')"
          >
            <option>Planning</option>
            <option>On track</option>
            <option>At risk</option>
            <option>Off track</option>
          </select>
        </div>
        <div>
          <span class="muted small">Lifecycle</span
          ><select
            :value="project.status"
            :disabled="busy || !canWrite"
            aria-label="Project lifecycle"
            @change="saveProject($event, 'status')"
          >
            <option>Open</option>
            <option>On hold</option>
            <option>Completed</option>
            <option>Cancelled</option>
          </select>
        </div>
        <div>
          <span class="muted small">Due date</span
          ><strong>{{ dateLabel(project.expected_end_date) }}</strong>
        </div>
        <div>
          <span class="muted small">Visible tasks completed</span
          ><strong>{{ done }} / {{ tasks.length }}</strong>
        </div>
      </div>
      <p v-if="project.notes" class="project-description">{{ project.notes }}</p>
      <HandoverLinks target-type="Project" :name="project.name" />
      <div class="view-toolbar">
        <div class="segmented">
          <button :class="{ active: view === 'List' }" @click="view = 'List'">
            <List :size="16" />List</button
          ><button :class="{ active: view === 'Board' }" @click="view = 'Board'">
            <Columns3 :size="16" />Board
          </button>
        </div>
        <label class="search-field"
          ><Search :size="17" /><input
            v-model="query"
            aria-label="Search tasks"
            placeholder="Search tasks…" /></label
        ><a
          v-if="!isPreview"
          :href="`/app/project/${encodeURIComponent(project.name)}`"
          class="desk-link"
          >Open in ERPNext<ArrowUpRight :size="15"
        /></a>
      </div>
      <div v-if="!tasks.length" class="empty-state">
        <CircleCheck :size="34" />
        <h3>A clear plan starts with one task</h3>
        <p>Add your first task to start delivering.</p>
        <button
          v-if="canWrite && session.boot?.can_create_task"
          class="button primary"
          @click="edit()"
        >
          Add task
        </button>
      </div>
      <template v-else-if="view === 'List'"
        ><div v-for="section in sections" :key="section" class="task-section">
          <h3>
            {{ section
            }}<span>{{
              filtered.filter((t) => (t.esafe_section || 'Delivery') === section).length
            }}</span>
          </h3>
          <div class="table-wrap">
            <table class="task-table">
              <thead>
                <tr>
                  <th>Task</th>
                  <th>Owner</th>
                  <th>Due date</th>
                  <th>Status</th>
                  <th>Effort</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="task in filtered.filter(
                    (t) => (t.esafe_section || 'Delivery') === section,
                  )"
                  :key="task.name"
                >
                  <td>
                    <button class="task-link" @click="edit(task)">
                      <CircleCheck
                        v-if="task.status === 'Completed'"
                        :size="19"
                        class="done-icon"
                      /><Circle v-else :size="19" /><span
                        :class="{ 'completed-title': task.status === 'Completed' }"
                        >{{ task.subject }}</span
                      >
                    </button>
                  </td>
                  <td>
                    <span class="owner-cell"
                      ><span class="avatar">{{
                        owner(task.esafe_owner).charAt(0).toUpperCase()
                      }}</span
                      >{{ owner(task.esafe_owner) }}</span
                    >
                  </td>
                  <td class="date-cell">{{ dateLabel(task.exp_end_date) }}</td>
                  <td>
                    <span
                      class="task-status"
                      :class="
                        task.status === 'Completed'
                          ? 'success'
                          : task.status === 'Working'
                            ? 'planning'
                            : 'neutral'
                      "
                      >{{ statusLabel[task.status] }}</span
                    >
                  </td>
                  <td class="date-cell">{{ task.expected_time || 0 }}h</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
        <div v-if="!filtered.length" class="empty-state">No matching tasks.</div></template
      >
      <div v-else class="board">
        <section
          v-for="state in [
            ...statuses,
            'Overdue' as const,
            'Template' as const,
            'Cancelled' as const,
          ]"
          :key="state"
          class="board-column"
        >
          <h3>
            {{ statusLabel[state]
            }}<span>{{ filtered.filter((t) => t.status === state).length }}</span>
          </h3>
          <button
            v-for="task in filtered.filter((t) => t.status === state)"
            :key="task.name"
            class="task-card"
            @click="edit(task)"
          >
            <span class="muted small">{{ task.esafe_section }}</span><strong>{{
              task.subject
            }}</strong>
            <div>
              <span>{{ dateLabel(task.exp_end_date) }}</span><span class="avatar">{{
                owner(task.esafe_owner).charAt(0).toUpperCase()
              }}</span>
            </div>
          </button>
          <p v-if="!filtered.some((t) => t.status === state)" class="board-empty">No tasks</p>
        </section>
      </div>
      <p class="muted small list-footnote">
        Showing up to 500 tasks you can access. Open a task to edit its details or change its
        status.
      </p>
      <TaskDrawer
        v-if="drawer"
        :key="selected?.name ?? 'new'"
        :project="project.name"
        :task="selected"
        @close="closeDrawer"
        @saved="saved"
      />
    </template>
  </div>
</template>
