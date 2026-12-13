<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { CircleCheck, Search } from '@lucide/vue'
import { api } from '../api'
import type { Task } from '../types'
import { dateLabel, statusLabel, today } from '../domain'
import TaskDrawer from '../components/TaskDrawer.vue'
const tasks = ref<Task[]>([]),
  selected = ref<Task>(),
  error = ref(''),
  loading = ref(true),
  query = ref(''),
  includeDone = ref(false)
const filtered = computed(() =>
  tasks.value.filter(
    (t) =>
      (includeDone.value || !['Completed', 'Cancelled'].includes(t.status)) &&
      t.subject.toLowerCase().includes(query.value.toLowerCase()),
  ),
)
async function load() {
  loading.value = true
  error.value = ''
  try {
    tasks.value = await api.myTasks()
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    loading.value = false
  }
}
async function saved() {
  selected.value = undefined
  await load()
}
onMounted(load)
</script>
<template>
  <div class="page">
    <div class="page-heading">
      <div>
        <h1>My Tasks</h1>
        <p>Your work, with a clear next step.</p>
      </div>
    </div>
    <div class="view-toolbar">
      <label class="search-field"
        ><Search :size="17" /><input
          v-model="query"
          aria-label="Search my tasks"
          placeholder="Find a task…" /></label
      ><label class="checkbox-label"
        ><input type="checkbox" v-model="includeDone" />Include completed</label
      >
    </div>
    <div v-if="error" class="error-box" role="alert">
      {{ error }}<button class="button" @click="load">Retry</button>
    </div>
    <div v-if="loading" class="loading-state">Loading your tasks…</div>
    <div v-else-if="!filtered.length" class="empty-state">
      <CircleCheck :size="34" />
      <h3>You're all caught up</h3>
      <p>No tasks match this view.</p>
    </div>
    <div v-else class="table-wrap">
      <table class="task-table">
        <thead>
          <tr>
            <th>Task</th>
            <th>Due date</th>
            <th>Status</th>
            <th>Effort</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="task in filtered" :key="task.name">
            <td>
              <button class="task-link" @click="selected = task">
                <CircleCheck :size="18" /><span>{{ task.subject }}</span></button
              ><router-link :to="`/projects/${task.project}`" class="task-project-link"
                >Open project</router-link
              >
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
    <p class="muted small list-footnote">
      Tasks with you as the ESAFE accountable owner · up to 500 records.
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
