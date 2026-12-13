<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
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
  route = useRoute()
const links = [
  { to: '/projects', label: 'Projects', icon: Layers },
  { to: '/tasks', label: 'My Tasks', icon: CircleCheck },
  { to: '/schedule', label: 'Team schedule', icon: CalendarDays },
  { to: '/appointments', label: 'Appointments', icon: CalendarClock },
  { to: '/checklists', label: 'Checklists', icon: ClipboardCheck },
  { to: '/boards', label: 'Planning boards', icon: StickyNote },
  { to: '/marketing', label: 'Social planner', icon: Send },
  { to: '/planner', label: 'AI Planner', icon: Sparkles },
  { to: '/integrations', label: 'Integrations', icon: Link2 },
]
async function load() {
  loading.value = true
  error.value = ''
  try {
    session.boot = await api.bootstrap()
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
        <router-view v-else />
      </main>
    </div>
  </div>
</template>
