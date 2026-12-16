<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Layers,
  CircleCheck,
  Sparkles,
  Menu,
  Monitor,
  ArrowUpRight,
  Link2,
  CalendarDays,
  ClipboardCheck,
  StickyNote,
  Send,
  CalendarClock,
} from '@lucide/vue'
import { api, isPreview, session } from './api'
const error = ref(''),
  loading = ref(true),
  mobileOpen = ref(false),
  route = useRoute(),
  router = useRouter()
function switchCompany() {
  try {
    localStorage.setItem('esafe-company:' + session.boot?.user, session.company)
  } catch {
    /* Storage may be unavailable. */
  }
  mobileOpen.value = false
  void router.push('/projects')
}
const links = [
  { to: '/projects', label: 'Projects', icon: Layers },
  { to: '/tasks', label: 'Tasks', icon: CircleCheck },
  { to: '/schedule', label: 'Team schedule', icon: CalendarDays },
  { to: '/appointments', label: 'Appointments', icon: CalendarClock },
  { to: '/checklists', label: 'Checklists', icon: ClipboardCheck },
  { to: '/boards', label: 'Planning boards', icon: StickyNote },
  { to: '/marketing', label: 'Social planner', icon: Send },
  { to: '/social-clients', label: 'Clients & channels', icon: Link2 },
  { to: '/planner', label: 'AI Planner', icon: Sparkles },
  { to: '/integrations', label: 'Integrations', icon: Link2 },
]
async function load() {
  loading.value = true
  error.value = ''
  try {
    session.boot = await api.bootstrap()
    let saved = ''
    try {
      saved = localStorage.getItem('esafe-company:' + session.boot.user) || ''
    } catch {
      /* Use all companies. */
    }
    session.company = session.boot.companies.some((c) => c.name === saved) ? saved : ''
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    loading.value = false
  }
}
onMounted(load)
</script>
<template>
  <div class="app-shell">
    <aside class="sidebar" :class="{ 'mobile-open': mobileOpen }">
      <router-link to="/projects" class="brand" @click="mobileOpen = false"
        ><span class="brand-mark">E</span
        ><span><strong>ESAFE</strong><small>Project Manager</small></span></router-link
      >
      <label v-if="session.boot" class="company-switch">
        <span>Company</span>
        <select v-model="session.company" aria-label="Switch company" @change="switchCompany">
          <option value="">All companies</option>
          <option
            v-for="company in session.boot.companies"
            :key="company.name"
            :value="company.name"
          >
            {{ company.name }}
          </option>
        </select>
      </label>
      <div class="nav-label">Workspace</div>
      <nav aria-label="Main navigation">
        <router-link
          v-for="item in links"
          :key="item.to"
          :to="item.to"
          :class="{ selected: route.path.startsWith(item.to) }"
          @click="mobileOpen = false"
          ><component :is="item.icon" :size="21" /><span>{{ item.label }}</span></router-link
        >
      </nav>
      <div class="sidebar-bottom">
        <Monitor :size="18" /><span>{{
          isPreview ? 'Preview workspace' : 'ERPNext workspace'
        }}</span>
      </div>
    </aside>
    <button
      v-if="mobileOpen"
      class="sidebar-scrim"
      aria-label="Close navigation"
      @click="mobileOpen = false"
    ></button>
    <div class="main-shell">
      <header class="topbar">
        <button
          class="icon-button mobile-menu"
          aria-label="Open navigation"
          @click="mobileOpen = !mobileOpen"
        >
          <Menu :size="22" />
        </button>
        <div class="breadcrumb">
          Workspace <span>/</span
          ><strong>{{
            links.find((item) => route.path.startsWith(item.to))?.label ||
            (route.path.startsWith('/planner')
              ? 'AI Planner'
              : route.path.startsWith('/integrations')
                ? 'Integrations'
                : route.path.startsWith('/tasks')
                  ? 'My Tasks'
                  : 'Projects')
          }}</strong>
        </div>
        <div id="header-search"></div>
        <span class="topbar-note" v-if="isPreview && route.path !== '/projects'"
          >Sample data · saved in this browser</span
        ><a v-if="!isPreview" class="desk-link" href="/app"
          >ERPNext Desk <ArrowUpRight :size="15"
        /></a>
      </header>
      <main id="main-content">
        <div v-if="loading" class="loading-state" role="status">Opening your workspace…</div>
        <div v-else-if="error" class="page">
          <div class="error-box" role="alert">
            {{ error }} <button class="button" @click="load">Retry</button>
          </div>
        </div>
        <router-view v-else :key="session.company" />
      </main>
    </div>
  </div>
</template>
