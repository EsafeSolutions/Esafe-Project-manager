<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { RefreshCw, ArrowLeft, ArrowRight, Link2, Inbox } from '@lucide/vue'
import { api, isPreview } from '../api'
import { integrationApi } from '../integrationApi'
import type { ConnectorCapabilities, Project, SourceKind, SourceRecord } from '../types'
import HandoverForm from '../components/HandoverForm.vue'
const route = useRoute(),
  router = useRouter(),
  capabilities = ref<ConnectorCapabilities>(),
  items = ref<SourceRecord[]>([]),
  projects = ref<Project[]>([]),
  selected = ref<SourceRecord>(),
  loading = ref(true),
  detailLoading = ref(false),
  error = ref(''),
  detailError = ref(''),
  offset = ref(0),
  hasMore = ref(false)
const kind = ref<SourceKind>(route.query.kind === 'ticket' ? 'ticket' : 'deal')
async function load() {
  loading.value = true
  error.value = ''
  try {
    capabilities.value = await integrationApi.capabilities()
    projects.value = await api.projects()
    if (capabilities.value[kind.value].available) {
      const data = await integrationApi.sources(kind.value, offset.value)
      items.value = data.items
      hasMore.value = data.has_more
    } else {
      items.value = []
      hasMore.value = false
    }
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    loading.value = false
  }
}
async function choose(name: string) {
  detailLoading.value = true
  detailError.value = ''
  selected.value = undefined
  const requestedKind = kind.value
  try {
    const record = await integrationApi.detail(requestedKind, name)
    if (kind.value === requestedKind && route.query.source === name) selected.value = record
  } catch (e) {
    detailError.value = (e as Error).message
  } finally {
    detailLoading.value = false
  }
}
async function review(name: string) {
  if (route.query.source === name) {
    await choose(name)
    return
  }
  await router.replace({ path: '/integrations', query: { kind: kind.value, source: name } })
}
async function switchKind(next: SourceKind) {
  offset.value = 0
  detailError.value = ''
  await router.replace({ path: '/integrations', query: { kind: next } })
}
async function page(delta: number) {
  offset.value = Math.max(0, offset.value + delta)
  await load()
}
async function converted() {
  const name = selected.value?.name
  await load()
  if (name) await choose(name)
}
async function reload() {
  await load()
  if (typeof route.query.source === 'string' && capabilities.value?.[kind.value].available)
    await choose(route.query.source)
}
watch(
  () => [route.query.kind, route.query.source],
  async () => {
    const next = route.query.kind === 'ticket' ? 'ticket' : 'deal'
    if (next !== kind.value) {
      kind.value = next
      offset.value = 0
      selected.value = undefined
      await load()
    }
    if (typeof route.query.source === 'string' && capabilities.value?.[kind.value].available)
      await choose(route.query.source)
    else selected.value = undefined
  },
)
onMounted(reload)
</script>
<template>
  <div class="page integrations-page">
    <div class="page-heading">
      <div>
        <h1>Integrations</h1>
        <p>Turn sales and support into delivery work.</p>
      </div>
      <button class="button" :disabled="loading || detailLoading" @click="reload">
        <RefreshCw :size="16" />Refresh
      </button>
    </div>
    <p class="integration-mode muted small">
      {{
        isPreview
          ? 'Sample connectors · no live CRM or Helpdesk records are accessed.'
          : 'Same-site connectors · your source and destination permissions are checked on every handover.'
      }}
    </p>
    <div class="tabs" role="tablist" aria-label="Integration sources">
      <button
        role="tab"
        :aria-selected="kind === 'deal'"
        :class="{ active: kind === 'deal' }"
        @click="switchKind('deal')"
      >
        CRM deals</button
      ><button
        role="tab"
        :aria-selected="kind === 'ticket'"
        :class="{ active: kind === 'ticket' }"
        @click="switchKind('ticket')"
      >
        Helpdesk tickets
      </button>
    </div>
    <p v-if="error" class="error-box" role="alert">{{ error }}</p>
    <div v-if="loading" class="loading-state" role="status">Loading source records…</div>
    <div v-else-if="capabilities && !capabilities[kind].available" class="empty-state">
      <Link2 :size="32" />
      <h3>
        {{ kind === 'deal' ? 'CRM connector unavailable' : 'Helpdesk connector unavailable' }}
      </h3>
      <p>{{ capabilities[kind].reason }}</p>
    </div>
    <div v-else-if="!error" class="handover-layout">
      <section class="handover-sources">
        <div class="source-list-heading">
          <h2>{{ kind === 'deal' ? 'Sales handovers' : 'Support escalations' }}</h2>
          <p>
            {{
              kind === 'deal'
                ? 'Won deals are eligible for a delivery project.'
                : 'Open or paused tickets can become delivery tasks.'
            }}
          </p>
        </div>
        <div class="table-wrap">
          <table class="source-table">
            <thead>
              <tr>
                <th>{{ kind === 'deal' ? 'Deal' : 'Ticket' }}</th>
                <th>Status</th>
                <th>Handover</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="item in items"
                :key="item.name"
                :class="{ 'selected-source': selected?.name === item.name }"
              >
                <td>
                  <button
                    class="source-select"
                    :aria-label="`Review handover for ${item.title}`"
                    @click="review(item.name)"
                  >
                    <strong>{{ item.title }}</strong><small>{{ item.name }}</small>
                  </button>
                </td>
                <td>
                  <span class="status-badge" :class="item.eligible ? 'success' : 'neutral'">{{
                    item.status
                  }}</span>
                </td>
                <td>
                  <span v-if="item.link" class="source-linked"
                    ><Link2 :size="13" />{{
                      item.link.restricted ? 'Linked · restricted' : 'Linked'
                    }}</span
                  ><span v-else class="muted small">{{
                    item.eligible ? 'Ready for review' : 'Not eligible'
                  }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-if="!items.length" class="empty-state">
          <Inbox :size="28" />
          <h3>No accessible source records</h3>
          <p>
            Create work in {{ kind === 'deal' ? 'Frappe CRM' : 'Frappe Helpdesk' }} first, then
            refresh.
          </p>
        </div>
        <footer class="source-pagination">
          <span class="muted small"
            >Page {{ Math.floor(offset / 25) + 1 }} · up to 25 accessible records</span
          ><button
            class="icon-button"
            aria-label="Previous sources"
            :disabled="offset === 0"
            @click="page(-25)"
          >
            <ArrowLeft :size="17" /></button
          ><button
            class="icon-button"
            aria-label="Next sources"
            :disabled="!hasMore"
            @click="page(25)"
          >
            <ArrowRight :size="17" />
          </button>
        </footer>
      </section>
      <div v-if="detailLoading" class="handover-review loading-state" role="status">
        Loading the handover…
      </div>
      <div v-else-if="detailError" class="handover-review">
        <p class="error-box" role="alert">{{ detailError }}</p>
        <button class="button" @click="reload">Retry</button>
      </div>
      <HandoverForm
        v-else-if="selected"
        :key="`${selected.kind}:${selected.name}:${selected.modified}`"
        :source="selected"
        :projects="projects"
        @converted="converted"
        @reload="reload"
      />
      <div v-else class="handover-review review-empty">
        <Link2 :size="30" />
        <h2>Review before creating work</h2>
        <p>Select a source to confirm the customer, destination and delivery scope.</p>
        <span class="helper-text"
          >Private conversations and SLA details stay in the source app.</span
        >
      </div>
    </div>
  </div>
</template>
