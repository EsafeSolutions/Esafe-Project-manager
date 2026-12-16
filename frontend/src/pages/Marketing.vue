<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Plus, Send } from '@lucide/vue'
import { api } from '../api'
import { operations } from '../operationsApi'
import type { OpRecord } from '../operationsTypes'
import type { Project } from '../types'
import { monthDays, postsCSV, socialPlatforms, socialStatuses } from '../socialDomain'
import OperationForm from '../components/OperationForm.vue'
const route = useRoute()
const posts = ref<OpRecord[]>([]), projects = ref<Project[]>([])
const project = ref(String(route.query.project || '')), channel = ref(''), status = ref(''), search = ref('')
const view = ref('Calendar'), error = ref(''), loading = ref(true)
const month = ref(new Date().toISOString().slice(0, 7)), selectedDay = ref('')
const form = ref<{ record?: OpRecord }>()
const filtered = computed(() => posts.value.filter(p =>
  (!channel.value || p.platform === channel.value) && (!status.value || p.status === status.value) &&
  (!search.value || [p.title, p.caption, p.platform].join(' ').toLowerCase().includes(search.value.toLowerCase()))))
const days = computed(() => monthDays(month.value))
const monthLabel = computed(() => new Date(month.value + '-01T12:00:00Z').toLocaleDateString(undefined, { month: 'long', year: 'numeric', timeZone: 'UTC' }))
const agenda = computed(() => [...filtered.value].sort((a,b) => (a.publish_at || '9999').localeCompare(b.publish_at || '9999')))
const unscheduled = computed(() => filtered.value.filter(p => !p.publish_at))
function shiftMonth(offset: number) {
  const date = new Date(month.value + '-01T12:00:00Z')
  date.setUTCMonth(date.getUTCMonth() + offset)
  month.value = date.toISOString().slice(0, 7)
}
function createPost(day = '') { selectedDay.value = day; form.value = {} }
function exportPosts() {
  const url = URL.createObjectURL(new Blob([postsCSV(filtered.value)], { type: 'text/csv;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url; link.download = 'esafe-social-content.csv'; link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
let loadId = 0
async function load() {
  const id = ++loadId
  loading.value = true; error.value = ''
  try {
    const result = await Promise.all([operations.list('post', {
      project: project.value || undefined,
      task: typeof route.query.task === 'string' ? route.query.task : undefined,
    }), api.projects()])
    if (id === loadId) [posts.value, projects.value] = result
  } catch (e) { if (id === loadId) error.value = (e as Error).message }
  finally { if (id === loadId) loading.value = false }
}
async function saved() { form.value = undefined; await load() }
watch(() => [route.query.project, route.query.task], () => { project.value = String(route.query.project || ''); void load() })
onMounted(load)
</script>
<template>
  <div class="page operations-page">
    <div class="page-heading">
      <div><div class="eyebrow">CONTENT & CAMPAIGNS</div><h1>Social media manager</h1><p>Your content, campaigns, and publishing plan in one workspace.</p></div>
      <div class="inline-actions"><button class="button" :disabled="loading || !!error || !filtered.length" @click="exportPosts">Export CSV</button><button class="button primary" @click="createPost()"><Plus :size="18" />Create post</button></div>
    </div>
    <div class="scope-note"><Send :size="17" />This calendar plans content. Use Clients & channels to schedule API delivery, or record a link after manual publishing.</div>
    <div class="ops-toolbar social-tabs"><div class="tabs" role="tablist" aria-label="Social workspace"><button v-for="v in ['Calendar', 'Workflow', 'Publishing agenda', 'Reports', 'Accounts', 'Inbox']" :key="v" role="tab" :aria-selected="view === v" :class="{ active: view === v }" @click="view = v">{{ v }}</button></div></div>
    <div class="ops-toolbar social-search">
      <input v-model="search" type="search" aria-label="Search posts" placeholder="Search titles, captions, or platforms…" />
      <select v-model="project" aria-label="Filter social project" @change="load"><option value="">All permitted projects</option><option v-for="p in projects" :key="p.name" :value="p.name">{{ p.project_name }}</option></select>
      <select v-model="channel" aria-label="Filter channel"><option value="">All channels</option><option v-for="c in socialPlatforms" :key="c">{{ c }}</option></select>
      <select v-model="status" aria-label="Filter post status"><option value="">All statuses</option><option v-for="s in socialStatuses" :key="s">{{ s }}</option></select>
      <span class="helper-text" aria-live="polite">{{ filtered.length }} posts</span>
    </div>
    <div v-if="error" class="error-box" role="alert">{{ error }} <button class="button" @click="load">Retry</button></div>
    <div v-if="loading" class="loading-state">Loading content plan…</div>
    <template v-else-if="!error">
      <section v-if="view === 'Calendar'">
        <div class="ops-toolbar"><div class="inline-actions"><button class="button" aria-label="Previous month" @click="shiftMonth(-1)">Previous</button><h2>{{ monthLabel }}</h2><button class="button" aria-label="Next month" @click="shiftMonth(1)">Next</button></div><div class="inline-actions"><button class="button" @click="month = new Date().toISOString().slice(0, 7)">Today</button><span class="helper-text">Planned times in UTC</span></div></div>
        <div class="social-calendar-scroll"><div class="social-calendar">
          <strong v-for="day in ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']" :key="day" class="social-weekday">{{ day }}</strong>
          <section v-for="day in days" :key="day" class="social-day" :class="{ outside: !day.startsWith(month), today: day === new Date().toISOString().slice(0, 10) }" :aria-label="day">
            <button class="social-day-add" :aria-label="'Create post for ' + day" @click="createPost(day)">{{ Number(day.slice(-2)) }}<Plus :size="12" /></button>
            <button v-for="p in filtered.filter(p => p.publish_at.slice(0, 10) === day)" :key="p.name" class="social-calendar-post" :disabled="!p.can_write" @click="form = { record: p }"><small>{{ p.publish_at.slice(11, 16) }} · {{ p.platform }}</small><strong>{{ p.title }}</strong><small>{{ p.status }}</small></button>
          </section>
        </div></div>
        <div class="social-unscheduled"><h3>Unscheduled · {{ unscheduled.length }}</h3><p v-if="!unscheduled.length" class="helper-text">Every post has a planned date.</p><button v-for="p in unscheduled" :key="p.name" class="button" :disabled="!p.can_write" @click="form = { record: p }">{{ p.platform }} · {{ p.title }}</button></div>
      </section>
      <div v-else-if="view === 'Workflow'" class="social-columns">
        <section v-for="s in socialStatuses" :key="s" class="social-column"><header><strong>{{ s }}</strong><span>{{ filtered.filter(p => p.status === s).length }}</span></header>
          <article v-for="p in filtered.filter(p => p.status === s)" :key="p.name" class="social-card"><span class="channel-tag">{{ p.platform }}</span><h3>{{ p.title }}</h3><p>{{ p.caption || 'No caption yet.' }}</p><span class="small muted">{{ p.publish_at ? p.publish_at.replace('T', ' ') + ' UTC' : 'Unscheduled' }}</span><router-link :to="{ path: '/projects/' + p.project, query: p.task ? { task: p.task } : {} }">{{ p.task ? 'Open task' : 'Open project' }} ↗</router-link><div class="inline-actions"><a v-if="p.asset_url" :href="p.asset_url" target="_blank" rel="noopener noreferrer">Assets ↗</a><a v-if="p.published_url" :href="p.published_url" target="_blank" rel="noopener noreferrer">Live post ↗</a><button v-if="p.can_write" class="button" @click="form = { record: p }">Edit post</button></div></article>
          <p v-if="!filtered.some(p => p.status === s)" class="helper-text">No posts in this stage.</p>
        </section>
      </div>
      <div v-else-if="view === 'Publishing agenda'" class="publishing-agenda"><p v-if="!agenda.length" class="helper-text">No posts match your filters.</p><article v-for="p in agenda" :key="p.name" class="appointment-card"><div class="appointment-date"><strong>{{ p.publish_at ? p.publish_at.slice(0, 10) : 'Unscheduled' }}</strong><span>{{ p.publish_at ? p.publish_at.slice(11, 16) + ' UTC' : 'Choose a time' }}</span></div><div><span class="channel-tag">{{ p.platform }} · {{ p.status }}</span><h3>{{ p.title }}</h3><p>{{ projects.find(x => x.name === p.project)?.project_name || p.project }}</p></div><button v-if="p.can_write" class="button" @click="form = { record: p }">Edit post</button></article></div>
      <section v-else-if="view === 'Reports'" class="social-report"><h2>Content pipeline</h2><p class="helper-text">Counts reflect saved posts and current filters. Published status is recorded manually. Platform reach, engagement, and followers are not connected.</p><div class="social-summary"><article v-for="s in socialStatuses" :key="s"><span>{{ s }}</span><strong>{{ filtered.filter(p => p.status === s).length }}</strong></article></div><h3>Content by platform</h3><div v-for="platform in socialPlatforms" :key="platform" class="social-report-row"><strong>{{ platform }}</strong><meter :value="filtered.filter(p => p.platform === platform).length" :max="Math.max(filtered.length, 1)" :aria-label="platform + ' share of content'" /><span>{{ filtered.filter(p => p.platform === platform).length }} posts</span></div></section>
      <section v-else-if="view === 'Accounts'" class="social-report"><h2>Client account connections</h2><p>Connect and check each client�s Facebook, Instagram, WhatsApp, TikTok, Google Business, and website analytics accounts.</p><router-link class="button primary" to="/social-clients">Manage clients & channels</router-link></section>
      <section v-else class="social-report"><h2>Shared inbox</h2><p>Choose a client workspace to manage its WhatsApp conversations and assignments.</p><router-link class="button primary" to="/social-clients">Open client workspaces</router-link></section>
    </template>
    <OperationForm v-if="form" kind="post" :record="form.record" :day="selectedDay || undefined" :project="project || undefined" :task="typeof route.query.task === 'string' ? route.query.task : undefined" @close="form = undefined" @saved="saved" />
  </div>
</template>
<style scoped>
.social-tabs .tabs { flex-wrap: wrap; }
.social-search { flex-wrap: wrap; gap: 10px; }
.social-search input { flex: 1; min-width: 200px; }
.social-search select { max-width: 240px; }
.social-calendar-scroll { overflow-x: auto; border: 1px solid var(--line, #e4e6ed); border-radius: 12px; }
.social-calendar { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); min-width: 700px; background: white; }
.social-weekday { padding: 12px; font-size: 12px; background: #f7f5ff; }
.social-day { min-height: 130px; padding: 8px; border-top: 1px solid #e4e6ed; border-right: 1px solid #e4e6ed; }
.social-day.outside { background: #f8f9fb; }
.social-day.today { background: #f1edff; }
.social-day-add { display: flex; align-items: center; justify-content: space-between; width: 100%; padding: 4px; border: 0; background: transparent; color: inherit; cursor: pointer; font-size: 12px; }
.social-calendar-post { display: grid; gap: 5px; text-align: left; width: 100%; margin-top: 7px; padding: 8px; border: 1px solid #ded6fa; border-left: 3px solid #6750d8; border-radius: 6px; background: white; color: #33285d; cursor: pointer; overflow-wrap: anywhere; }
.social-calendar-post strong { font-size: 12px; line-height: 1.4; }
.social-calendar-post small { font-size: 10px; }
.social-unscheduled { padding: 20px 0; }
.social-unscheduled .button { margin: 4px 8px 4px 0; white-space: normal; text-align: left; }
.social-report { padding: 24px; background: white; border: 1px solid #e4e6ed; border-radius: 12px; }
.social-summary { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin: 24px 0; }
.social-summary article { padding: 16px; background: #f7f5ff; border-radius: 8px; display: grid; gap: 8px; font-size: 13px; }
.social-summary strong { font-size: 28px; }
.social-report-row { display: flex; align-items: center; gap: 16px; padding: 16px 0; border-bottom: 1px solid #e4e6ed; font-size: 13px; }
.social-report-row strong { width: 110px; }
.social-report-row meter { flex: 1; min-width: 40px; accent-color: #6750d8; }
@media (max-width: 700px) { .social-summary { grid-template-columns: repeat(2, 1fr); } .social-search select { max-width: 100%; flex: 1; min-width: 120px; } .social-report { padding: 16px; } }
</style>
