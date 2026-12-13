<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { Plus, ClipboardCheck, Camera, ExternalLink, Save } from '@lucide/vue'
import { api, session } from '../api'
import { operations } from '../operationsApi'
import { newItem, type OpRecord, type Evidence } from '../operationsTypes'
import type { Project } from '../types'
import OperationForm from '../components/OperationForm.vue'
const route = useRoute(),
  records = ref<OpRecord[]>([]),
  projects = ref<Project[]>([]),
  selected = ref<OpRecord>(),
  photos = ref<Evidence[]>([]),
  project = ref(String(route.query.project || '')),
  error = ref(''),
  message = ref(''),
  busy = ref(false),
  loading = ref(true),
  form = ref<'checklist' | 'template'>(),
  reopen = ref('')
const writable = computed(
    () => !!selected.value?.can_write && selected.value.status !== 'Completed',
  ),
  manager = computed(() => session.boot?.can_manage_resources ?? session.boot?.can_manage_settings)
const count = (r: OpRecord) => r.items.filter((i) => i.result !== 'Pending').length
async function load() {
  loading.value = true
  error.value = ''
  try {
    ;[records.value, projects.value] = await Promise.all([
      operations.list('checklist', {
        project: project.value || undefined,
        task: typeof route.query.task === 'string' ? route.query.task : undefined,
      }),
      api.projects(),
    ])
    if (selected.value) {
      const r = records.value.find((r) => r.name === selected.value?.name)
      if (r) await select(r)
    }
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    loading.value = false
  }
}
async function select(r: OpRecord) {
  try {
    selected.value = await operations.get('checklist', r.name)
    photos.value = await operations.evidence(r.name)
    message.value = ''
    error.value = ''
    reopen.value = ''
  } catch (e) {
    error.value = (e as Error).message
  }
}
async function save(status?: string) {
  if (!selected.value) return
  busy.value = true
  error.value = ''
  try {
    selected.value = await operations.save('checklist', {
      ...selected.value,
      status: status || selected.value.status,
      reopen_reason: reopen.value || selected.value.reopen_reason,
    })
    message.value =
      status === 'Completed'
        ? 'Checklist completed. Linked task status is unchanged.'
        : 'Checklist saved.'
    records.value = await operations.list('checklist', {
      project: project.value || undefined,
      task: typeof route.query.task === 'string' ? route.query.task : undefined,
    })
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
async function upload(event: Event, key: string) {
  const input = event.target as HTMLInputElement,
    file = input.files?.[0]
  if (!selected.value || !file) return
  busy.value = true
  error.value = ''
  try {
    await operations.photo('checklist', selected.value, file, key)
    photos.value = await operations.evidence(selected.value.name)
    message.value = 'Private photo evidence uploaded.'
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
    input.value = ''
  }
}
async function created(r: OpRecord) {
  const kind = form.value
  form.value = undefined
  if (kind === 'checklist') {
    await load()
    await select(r)
  } else message.value = 'Template saved. Select it when creating a checklist.'
}
async function reloadSelected() {
  if (selected.value) await select(selected.value)
  else await load()
}
onMounted(load)
function changeProject() {
  selected.value = undefined
  void load()
}
</script>
<template>
  <div class="page operations-page">
    <div class="page-heading">
      <div>
        <div class="eyebrow">QUALITY & HANDOVER</div>
        <h1>Project checklists</h1>
        <p>Turn acceptance criteria into a clear, evidenced record.</p>
      </div>
      <div class="inline-actions">
        <button v-if="manager" class="button" @click="form = 'template'">New template</button
        ><button class="button primary" @click="form = 'checklist'">
          <Plus :size="18" />New checklist
        </button>
      </div>
    </div>
    <div class="ops-toolbar">
      <span class="muted">{{ records.length }} checklists · project and task linked</span
      ><label class="inline-filter"
        >Project<select v-model="project" @change="changeProject">
          <option value="">All permitted projects</option>
          <option v-for="p in projects" :key="p.name" :value="p.name">{{ p.project_name }}</option>
        </select></label
      >
    </div>
    <div v-if="error" class="error-box" role="alert">
      {{ error }} <button class="button" @click="reloadSelected">Reload saved version</button>
    </div>
    <p v-if="message" class="scope-note" role="status">{{ message }}</p>
    <div v-if="loading" class="loading-state">Loading checklists…</div>
    <div v-else class="checklist-layout">
      <aside class="checklist-index">
        <button
          v-for="r in records"
          :key="r.name"
          class="checklist-summary"
          :class="{ selected: selected?.name === r.name }"
          @click="select(r)"
        >
          <span class="status-badge" :class="r.status === 'Completed' ? 'success' : 'planning'">{{
            r.status
          }}</span><strong>{{ r.title }}</strong
          ><small>{{ projects.find((p) => p.name === r.project)?.project_name || r.project }}</small
          ><span class="workload-meter"
            ><span :style="{ width: (count(r) / r.items.length) * 100 + '%' }" /></span
          ><small>{{ count(r) }} of {{ r.items.length }} checked</small>
        </button>
        <div v-if="!records.length" class="ops-empty">
          <ClipboardCheck :size="35" />
          <h3>No checklists yet</h3>
          <p>Create one from a template or start with your own criteria.</p>
        </div>
      </aside>
      <section v-if="selected" class="checklist-editor">
        <div class="section-heading">
          <div>
            <span class="eyebrow">{{ selected.status }}</span>
            <h2>{{ selected.title }}</h2>
          </div>
          <router-link
            class="button"
            :to="{
              path: '/projects/' + selected.project,
              query: selected.task ? { task: selected.task } : {},
            }"
            >{{ selected.task ? 'Open task' : 'Open project' }}<ExternalLink :size="15"
          /></router-link>
        </div>
        <p class="helper-text">
          Required items must have a result. Failed items need notes. Photo requirements may be
          waived with N/A. Completing this inspection does not complete the linked task.
        </p>
        <fieldset :disabled="!writable || busy" class="checklist-fieldset">
          <article v-for="(item, i) in selected.items" :key="item.item_key" class="checklist-item">
            <div class="item-number">{{ i + 1 }}</div>
            <div class="item-content">
              <label>Check item<input v-model="item.label" maxlength="200" required /></label>
              <div class="inline-actions">
                <span v-if="item.required" class="small muted">Required</span
                ><span v-if="item.photo_required" class="evidence-required"
                  ><Camera :size="14" />Photo required</span
                ><select v-model="item.result" :aria-label="'Result for ' + item.label">
                  <option>Pending</option>
                  <option>Pass</option>
                  <option>Fail</option>
                  <option>N/A</option>
                </select>
              </div>
              <label
                >Notes<textarea
                  v-model="item.notes"
                  rows="2"
                  maxlength="4000"
                  :placeholder="
                    item.result === 'Fail'
                      ? 'Describe the finding and corrective action.'
                      : 'Findings, measurements, or acceptance notes…'
                  "
                />
              </label>
              <div class="evidence-gallery">
                <a
                  v-for="p in photos.filter((p) => p.item_key === item.item_key)"
                  :key="p.name"
                  :href="p.url"
                  target="_blank"
                  rel="noopener noreferrer"
                  ><img
                    :src="p.url"
                    :alt="p.caption || 'Evidence for ' + item.label"
                    loading="lazy"
                  /><span>View photo ↗</span></a
                >
              </div>
              <label v-if="writable" class="photo-upload"
                ><Camera :size="17" /><span>{{
                  busy ? 'Uploading / saving…' : 'Upload photo'
                }}</span
                ><input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  :aria-label="'Upload photo for ' + item.label"
                  @change="upload($event, item.item_key)" /></label
              ><small v-if="writable" class="muted"
                >Save new items before uploading. JPEG, PNG, WebP · up to 8 MB. Private on Frappe;
                stored in this browser in preview.</small
              >
              <div v-if="writable" class="inline-actions">
                <label class="check-label"
                  ><input
                    v-model="item.required"
                    type="checkbox"
                    :true-value="1"
                    :false-value="0"
                  />Required</label
                ><label class="check-label"
                  ><input
                    v-model="item.photo_required"
                    type="checkbox"
                    :true-value="1"
                    :false-value="0"
                  />Photo required</label
                ><button
                  type="button"
                  class="text-button"
                  :disabled="photos.some((p) => p.item_key === item.item_key)"
                  @click="selected.items.splice(i, 1)"
                >
                  Remove item
                </button>
              </div>
            </div>
          </article>
        </fieldset>
        <div v-if="writable" class="editor-footer">
          <button
            class="button"
            :disabled="busy || selected.items.length >= 100"
            @click="selected.items.push(newItem())"
          >
            Add item
          </button>
          <div class="inline-actions">
            <button class="button" :disabled="busy" @click="save('In progress')">
              <Save :size="16" />Save progress</button
            ><button class="button primary" :disabled="busy" @click="save('Completed')">
              Complete checklist
            </button>
          </div>
        </div>
        <div v-if="selected.status === 'Completed' && manager" class="reopen-box">
          <label
            >Reason to reopen<input
              v-model="reopen"
              placeholder="What needs another review?"
              maxlength="1000" /></label
          ><button class="button" :disabled="busy || !reopen.trim()" @click="save('In progress')">
            Reopen checklist
          </button>
        </div>
      </section>
      <section v-else class="ops-empty checklist-placeholder">
        <ClipboardCheck :size="44" />
        <h2>Confidence at every handover</h2>
        <p>Select a checklist to record results, add photos, and track follow-up work.</p>
      </section>
    </div>
    <OperationForm
      v-if="form"
      :kind="form"
      :project="project || undefined"
      :task="typeof route.query.task === 'string' ? route.query.task : undefined"
      @close="form = undefined"
      @saved="created"
    />
  </div>
</template>
