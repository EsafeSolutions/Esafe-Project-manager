<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Sparkles, Plus, Search, ArrowRight, FolderOpen } from '@lucide/vue'
import { api, isPreview, session } from '../api'
import type { Project, Task } from '../types'
import { addDays, dateLabel, today } from '../domain'
import ProjectForm from '../components/ProjectForm.vue'
const projects = ref<Project[]>([]),
  tasks = ref<Task[]>([]),
  loading = ref(true),
  error = ref(''),
  query = ref(''),
  tab = ref('All projects'),
  showForm = ref(false),
  router = useRouter()
const filtered = computed(() =>
  projects.value.filter(
    (p) =>
      (tab.value === 'All projects' ||
        (tab.value === 'Active' ? p.status === 'Open' : p.status === 'Completed')) &&
      `${p.project_name} ${p.customer ?? ''}`.toLowerCase().includes(query.value.toLowerCase()),
  ),
)
const openTasks = computed(() =>
  tasks.value.filter((t) => !['Completed', 'Cancelled'].includes(t.status)),
)
const due = computed(
  () =>
    openTasks.value.filter(
      (t) =>
        t.exp_end_date &&
        t.exp_end_date.slice(0, 10) >= today() &&
        t.exp_end_date.slice(0, 10) <= addDays(today(), 7),
    ).length,
)
async function load() {
  loading.value = true
  error.value = ''
  try {
    ;[projects.value, tasks.value] = await Promise.all([api.projects(), api.myTasks()])
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    loading.value = false
  }
}
function created(name: string) {
  showForm.value = false
  router.push(`/projects/${name}`)
}
onMounted(load)
</script>
<template>
  <div class="page">
    <div class="page-heading">
      <div>
        <h1>Projects</h1>
        <p>Plan clearly. Deliver together.</p>
      </div>
      <div class="actions">
        <router-link class="button accent-outline" to="/planner"
          ><Sparkles :size="19" />Plan with AI</router-link
        ><button
          v-if="session.boot?.can_create_project"
          class="button primary"
          @click="showForm = true"
        >
          <Plus :size="19" />New project
        </button>
      </div>
    </div>
    <div class="tabs" role="tablist" aria-label="Project status">
      <button
        v-for="item in ['All projects', 'Active', 'Completed']"
        :key="item"
        role="tab"
        :aria-selected="tab === item"
        :class="{ active: tab === item }"
        @click="tab = item"
      >
        {{ item }}
      </button>
    </div>
    <div v-if="error" class="error-box" role="alert">
      {{ error }} <button class="button" @click="load">Retry</button>
    </div>
    <div v-if="loading" class="loading-state" role="status">Loading projects…</div>
    <template v-else-if="!error">
      <div class="stat-row">
        <div>
          <strong>{{ projects.filter((p) => p.status === 'Open').length }}</strong><span
            >Active projects</span
          >
        </div>
        <div>
          <strong>{{ openTasks.length }}</strong><span>My open tasks</span>
        </div>
        <div>
          <strong>{{ due }}</strong><span>Mine due in 7 days</span>
        </div>
      </div>
      <Teleport to="#header-search"
        ><label class="search-field"
          ><Search :size="17" /><input
            v-model="query"
            aria-label="Search projects"
            placeholder="Search projects or customers…" /></label
      ></Teleport>
      <div class="table-wrap">
        <table class="project-table">
          <thead>
            <tr>
              <th>Project</th>
              <th>Status</th>
              <th>Progress</th>
              <th>Due date</th>
              <th v-if="isPreview">Tasks</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(p, i) in filtered" :key="p.name">
              <td>
                <router-link :to="`/projects/${p.name}`" class="project-link"
                  ><span class="project-initial" :class="`color-${i % 4}`">{{
                    p.project_name.charAt(0).toUpperCase()
                  }}</span
                  ><span
                    ><strong>{{ p.project_name }}</strong
                    ><small>{{
                      p.customer ? 'Customer: ' + p.customer : 'Internal project'
                    }}</small></span
                  ></router-link
                >
              </td>
              <td>
                <span
                  class="status-badge"
                  :class="
                    p.status === 'Completed'
                      ? 'neutral'
                      : p.esafe_health === 'At risk' || p.esafe_health === 'Off track'
                        ? 'warning'
                        : p.esafe_health === 'On track'
                          ? 'success'
                          : 'planning'
                  "
                  ><i></i
                  >{{
                    p.status === 'Completed'
                      ? 'Completed'
                      : p.status === 'Cancelled' || p.status === 'On hold'
                        ? p.status
                        : p.esafe_health || 'Planning'
                  }}</span
                >
              </td>
              <td>
                <div class="progress-cell">
                  <div class="progress-track">
                    <span
                      :style="{ width: `${Math.max(0, Math.min(100, p.percent_complete ?? 0))}%` }"
                    ></span>
                  </div>
                  <span>{{ Math.round(p.percent_complete ?? 0) }}%</span>
                </div>
              </td>
              <td class="date-cell">{{ dateLabel(p.expected_end_date) }}</td>
              <td v-if="isPreview" class="date-cell">
                {{ p.completed_count }} / {{ p.task_count }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="!filtered.length" class="empty-state">
        <FolderOpen :size="34" />
        <h3>{{ query ? 'No matching projects' : 'Your next project starts here' }}</h3>
        <p>
          {{
            query
              ? 'Try another name or customer.'
              : 'Create a project or turn your brief into a plan.'
          }}
        </p>
      </div>
      <div class="ai-banner">
        <Sparkles :size="33" />
        <div>
          <h2>Start with a clear plan</h2>
          <p>Turn a brief into phases, tasks and milestones.</p>
        </div>
        <router-link to="/planner" class="button primary"
          >Create an AI plan<ArrowRight :size="17"
        /></router-link>
      </div> </template
    ><ProjectForm v-if="showForm" @close="showForm = false" @created="created" />
  </div>
</template>
