<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { Plus, Send, CalendarDays } from '@lucide/vue'
import { api } from '../api'
import { operations } from '../operationsApi'
import type { OpRecord } from '../operationsTypes'
import type { Project } from '../types'
import OperationForm from '../components/OperationForm.vue'
const route = useRoute(),
  posts = ref<OpRecord[]>([]),
  projects = ref<Project[]>([]),
  project = ref(String(route.query.project || '')),
  channel = ref(''),
  view = ref('Workflow'),
  error = ref(''),
  loading = ref(true),
  form = ref<{ record?: OpRecord }>()
const filtered = computed(() =>
    posts.value.filter((p) => !channel.value || p.platform === channel.value),
  ),
  statuses = ['Draft', 'Ready', 'Scheduled', 'Published']
async function load() {
  loading.value = true
  error.value = ''
  try {
    ;[posts.value, projects.value] = await Promise.all([
      operations.list('post', {
        project: project.value || undefined,
        task: typeof route.query.task === 'string' ? route.query.task : undefined,
      }),
      api.projects(),
    ])
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    loading.value = false
  }
}
async function saved() {
  form.value = undefined
  await load()
}
onMounted(load)
</script>
<template>
  <div class="page operations-page">
    <div class="page-heading">
      <div>
        <div class="eyebrow">CONTENT & CAMPAIGNS</div>
        <h1>Social media planner</h1>
        <p>Plan the message, prepare the creative, and keep the publishing record.</p>
      </div>
      <button class="button primary" @click="form = {}"><Plus :size="18" />Plan a post</button>
    </div>
    <div class="scope-note">
      <Send :size="17" />Content planning workspace · publishing is manual. Add the live post link
      after publishing.
    </div>
    <div class="ops-toolbar">
      <div class="tabs">
        <button
          v-for="v in ['Workflow', 'Publishing agenda']"
          :key="v"
          :class="{ active: view === v }"
          @click="view = v"
        >
          {{ v }}
        </button>
      </div>
      <div class="inline-actions">
        <select v-model="project" aria-label="Filter social project" @change="load">
          <option value="">All permitted projects</option>
          <option v-for="p in projects" :key="p.name" :value="p.name">
            {{ p.project_name }}
          </option></select
        ><select v-model="channel" aria-label="Filter channel">
          <option value="">All channels</option>
          <option
            v-for="c in ['Instagram', 'Facebook', 'LinkedIn', 'TikTok', 'YouTube', 'X']"
            :key="c"
          >
            {{ c }}
          </option>
        </select>
      </div>
    </div>
    <div v-if="error" class="error-box" role="alert">{{ error }}</div>
    <div v-if="loading" class="loading-state">Loading content plan…</div>
    <div v-else-if="view === 'Workflow'" class="social-columns">
      <section v-for="s in statuses" :key="s" class="social-column">
        <header>
          <strong>{{ s }}</strong><span>{{ filtered.filter((p) => p.status === s).length }}</span>
        </header>
        <article
          v-for="p in filtered.filter((p) => p.status === s)"
          :key="p.name"
          class="social-card"
        >
          <span class="channel-tag">{{ p.platform }}</span>
          <h3>{{ p.title }}</h3>
          <p>{{ p.caption || 'Add the post caption and creative brief.' }}</p>
          <span v-if="p.publish_at" class="small muted"
            ><CalendarDays :size="14" /> {{ p.publish_at.replace('T', ' ') }} UTC</span
          ><router-link
            :to="{ path: '/projects/' + p.project, query: p.task ? { task: p.task } : {} }"
            >{{ p.task ? 'Open task' : 'Open project' }} ↗</router-link
          >
          <div class="inline-actions">
            <a
              v-if="p.asset_url"
              class="text-button"
              :href="p.asset_url"
              target="_blank"
              rel="noopener noreferrer"
              >Assets ↗</a
            ><a
              v-if="p.published_url"
              class="text-button"
              :href="p.published_url"
              target="_blank"
              rel="noopener noreferrer"
              >Live post ↗</a
            ><button v-if="p.can_write" class="button" @click="form = { record: p }">
              Edit post
            </button>
          </div>
        </article>
        <p v-if="!filtered.some((p) => p.status === s)" class="helper-text">
          No posts in this stage.
        </p>
      </section>
    </div>
    <div v-else class="publishing-agenda">
      <article
        v-for="p in [...filtered].sort((a, b) =>
          (a.publish_at || '9999').localeCompare(b.publish_at || '9999'),
        )"
        :key="p.name"
        class="appointment-card"
      >
        <div class="appointment-date">
          <strong>{{ p.publish_at ? p.publish_at.slice(0, 10) : 'Unscheduled' }}</strong><span>{{
            p.publish_at ? p.publish_at.slice(11, 16) + ' UTC' : 'Choose a time'
          }}</span>
        </div>
        <div>
          <span class="channel-tag">{{ p.platform }} · {{ p.status }}</span>
          <h3>{{ p.title }}</h3>
          <p>{{ projects.find((x) => x.name === p.project)?.project_name || p.project }}</p>
        </div>
        <button v-if="p.can_write" class="button" @click="form = { record: p }">Edit post</button>
      </article>
    </div>
    <OperationForm
      v-if="form"
      kind="post"
      :record="form.record"
      :project="project || undefined"
      :task="typeof route.query.task === 'string' ? route.query.task : undefined"
      @close="form = undefined"
      @saved="saved"
    />
  </div>
</template>
