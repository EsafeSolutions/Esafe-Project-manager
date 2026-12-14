<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter, onBeforeRouteLeave } from 'vue-router'
import {
  Plus,
  StickyNote,
  FileText,
  Table2,
  Image,
  Video,
  Share2,
  Save,
  ZoomIn,
  ZoomOut,
  X,
  Move,
} from '@lucide/vue'
import { api } from '../api'
import { operations } from '../operationsApi'
import { newCard, type Card, type OpRecord } from '../operationsTypes'
import type { Project, Task } from '../types'
import { videoEmbed } from '../operationsDomain'
import { cellValue } from '../sheet'
import OperationForm from '../components/OperationForm.vue'
const route = useRoute(),
  router = useRouter(),
  boards = ref<OpRecord[]>([]),
  projects = ref<Project[]>([]),
  tasks = ref<Task[]>([]),
  project = ref(String(route.query.project || '')),
  board = ref<OpRecord>(),
  selected = ref(''),
  error = ref(''),
  message = ref(''),
  busy = ref(false),
  dirty = ref(false),
  form = ref(false),
  zoom = ref(0.8),
  loading = ref(true),
  confirmDiscard = ref(false),
  pending = ref<OpRecord>()
const card = computed(() => board.value?.canvas.cards.find((c) => c.id === selected.value)),
  writable = computed(() => !!board.value?.can_write)
const extent = computed(() => ({
  width: Math.max(1500, ...(board.value?.canvas.cards.map((c) => c.x + 400) || [])),
  height: Math.max(1100, ...(board.value?.canvas.cards.map((c) => c.y + 450) || [])),
}))
const label = (id: string) => tasks.value.find((t) => t.name === id)?.subject || id
async function load() {
  loading.value = true
  error.value = ''
  try {
    const [boardResult, projectResult] = await Promise.allSettled([
      operations.list('board', {
        project: project.value || undefined,
        task: typeof route.query.task === 'string' ? route.query.task : undefined,
      }),
      api.projects(),
    ])
    if (projectResult.status === 'fulfilled') projects.value = projectResult.value
    if (boardResult.status === 'rejected') throw boardResult.reason
    boards.value = boardResult.value
    const target = boards.value.find((b) => b.name === route.query.board)
    if (target) await open(target)
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    loading.value = false
  }
}
async function open(r: OpRecord, force = false) {
  if (dirty.value && !force) {
    pending.value = r
    confirmDiscard.value = true
    return
  }
  try {
    const [loaded, detail] = await Promise.all([
      operations.get('board', r.name),
      api.detail(r.project),
    ])
    board.value = loaded
    tasks.value = detail.tasks
    selected.value = ''
    dirty.value = false
    await router.replace({ query: { ...route.query, board: r.name } })
  } catch (e) {
    error.value = (e as Error).message
  }
}
function add(type: Card['type']) {
  if (!board.value || !writable.value) return
  const c = newCard(type, board.value.canvas.cards.length)
  board.value.canvas.cards.push(c)
  selected.value = c.id
  dirty.value = true
}
async function save() {
  if (!board.value) return
  busy.value = true
  error.value = ''
  try {
    board.value = await operations.save('board', board.value)
    dirty.value = false
    message.value = 'Board saved. Other members can open the saved version.'
    boards.value = await operations.list('board', { project: project.value || undefined })
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
async function created(r: OpRecord) {
  form.value = false
  boards.value = await operations.list('board', { project: project.value || undefined })
  await open(r, true)
}
async function share() {
  if (!board.value) return
  try {
    const url = new URL(window.location.href)
    url.hash =
      '/boards?project=' +
      encodeURIComponent(board.value.project) +
      '&board=' +
      encodeURIComponent(board.value.name)
    await navigator.clipboard.writeText(url.href)
    message.value =
      'Board link copied. Recipients need access to this project. Unsaved edits are not included.'
  } catch {
    message.value = 'Copy this page’s address to share it with project members.'
  }
}
async function photo(e: Event) {
  const input = e.target as HTMLInputElement,
    file = input.files?.[0]
  if (!file || !board.value || !card.value) return
  busy.value = true
  error.value = ''
  try {
    const r = await operations.photo('board', board.value, file)
    card.value.file = r.file
    card.value.url = r.url
    dirty.value = true
    message.value = 'Image uploaded privately. Save the board to keep its placement.'
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
    input.value = ''
  }
}
let moving: { id: string; x: number; y: number; cx: number; cy: number } | undefined
function down(e: PointerEvent, c: Card) {
  if (!writable.value) return
  selected.value = c.id
  moving = { id: c.id, x: c.x, y: c.y, cx: e.clientX, cy: e.clientY }
  ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
}
function move(e: PointerEvent) {
  if (!moving || !board.value) return
  const c = board.value.canvas.cards.find((c) => c.id === moving!.id)
  if (c) {
    c.x = Math.min(10000, Math.max(0, moving.x + (e.clientX - moving.cx) / zoom.value))
    c.y = Math.min(10000, Math.max(0, moving.y + (e.clientY - moving.cy) / zoom.value))
    dirty.value = true
  }
}
function keyboard(e: KeyboardEvent, c: Card) {
  const offsets: Record<string, [number, number]> = {
    ArrowLeft: [-20, 0],
    ArrowRight: [20, 0],
    ArrowUp: [0, -20],
    ArrowDown: [0, 20],
  }
  const offset = offsets[e.key]
  if (offset && writable.value) {
    e.preventDefault()
    c.x = Math.max(0, Math.min(10000, c.x + offset[0]))
    c.y = Math.max(0, Math.min(10000, c.y + offset[1]))
    dirty.value = true
  }
}
function row() {
  if (!card.value || card.value.rows.length >= 50) return
  card.value.rows.push(Array(card.value.rows[0]!.length).fill(''))
  dirty.value = true
}
function column() {
  if (!card.value || card.value.rows[0]!.length >= 12) return
  card.value.rows.forEach((r) => r.push(''))
  dirty.value = true
}
function docInsert(text: string) {
  if (card.value) {
    card.value.text += text
    dirty.value = true
  }
}
async function changeFilter() {
  if (dirty.value) {
    error.value = 'Save the current board before changing the project filter.'
    return
  }
  board.value = undefined
  await load()
}
onMounted(load)
onBeforeRouteLeave(() => !dirty.value || window.confirm('Discard unsaved board changes?'))
function beforeUnload(e: BeforeUnloadEvent) {
  if (dirty.value) {
    e.preventDefault()
    e.returnValue = ''
  }
}
onMounted(() => window.addEventListener('beforeunload', beforeUnload))
onUnmounted(() => window.removeEventListener('beforeunload', beforeUnload))
function discard() {
  confirmDiscard.value = false
  if (pending.value) void open(pending.value, true)
}
function removeCard() {
  if (board.value) {
    board.value.canvas.cards = board.value.canvas.cards.filter((c) => c.id !== selected.value)
    selected.value = ''
    dirty.value = true
  }
}
</script>
<template>
  <div class="page operations-page boards-page">
    <div class="page-heading">
      <div>
        <div class="eyebrow">VISUAL THINKING</div>
        <h1>Planning boards</h1>
        <p>Bring the brief, reference material, script, and next steps into one space.</p>
      </div>
      <button class="button primary" :disabled="dirty" @click="form = true">
        <Plus :size="18" />New board
      </button>
    </div>
    <div v-if="error" class="error-box" role="alert">
      {{ error }}
      <button class="button" :disabled="loading || dirty" @click="load">
        Retry loading boards
      </button>
    </div>
    <p v-if="message" class="scope-note" role="status">{{ message }}</p>
    <div class="ops-toolbar">
      <label class="inline-filter"
        >Project<select v-model="project" @change="changeFilter">
          <option value="">All permitted projects</option>
          <option v-for="p in projects" :key="p.name" :value="p.name">{{ p.project_name }}</option>
        </select></label
      >
      <div class="inline-actions">
        <span class="small muted">Saved boards</span
        ><button
          v-for="b in boards"
          :key="b.name"
          class="button"
          :class="{ selected: board?.name === b.name }"
          @click="open(b)"
        >
          {{ b.title }}
        </button>
      </div>
    </div>
    <div v-if="confirmDiscard" class="scope-note">
      Discard unsaved changes to open another board?<button class="button" @click="discard">
        Discard changes</button
      ><button class="button" @click="confirmDiscard = false">Keep editing</button>
    </div>
    <div v-if="loading" class="loading-state">Loading boards…</div>
    <template v-else-if="board"
      ><div class="board-heading">
        <div>
          <h2>{{ board.title }}</h2>
          <router-link
            :to="{
              path: '/projects/' + board.project,
              query: board.task ? { task: board.task } : {},
            }"
            >{{ board.task ? 'Open linked task' : 'Open project' }} ↗</router-link
          >
        </div>
        <div class="inline-actions">
          <span class="small muted"
            >{{ dirty ? 'Unsaved changes' : 'Saved version' }} ·
            {{ board.canvas.cards.length }} cards</span
          ><button class="button" @click="share"><Share2 :size="16" />Share board</button
          ><button v-if="writable" class="button primary" :disabled="busy || !dirty" @click="save">
            <Save :size="16" />Save board
          </button>
        </div>
      </div>
      <div class="board-toolbar">
        <div class="inline-actions">
          <button
            v-for="tool in [
              { type: 'note', label: 'Note', icon: StickyNote },
              { type: 'document', label: 'Document', icon: FileText },
              { type: 'table', label: 'Table', icon: Table2 },
              { type: 'media', label: 'Video / link', icon: Video },
              { type: 'image', label: 'Image', icon: Image },
            ] as const"
            :key="tool.type"
            class="button"
            :disabled="!writable || board.canvas.cards.length >= 100"
            @click="add(tool.type)"
          >
            <component :is="tool.icon" :size="16" />{{ tool.label }}
          </button>
        </div>
        <div class="inline-actions">
          <button
            class="icon-button"
            aria-label="Zoom out"
            @click="zoom = Math.max(0.4, zoom - 0.1)"
          >
            <ZoomOut :size="18" /></button
          ><span class="small">{{ Math.round(zoom * 100) }}%</span
          ><button
            class="icon-button"
            aria-label="Zoom in"
            @click="zoom = Math.min(1.5, zoom + 0.1)"
          >
            <ZoomIn :size="18" />
          </button>
        </div>
      </div>
      <div class="board-workspace" :class="{ 'has-inspector': !!card }">
        <div class="canvas-scroll">
          <div :style="{ width: extent.width * zoom + 'px', height: extent.height * zoom + 'px' }">
            <div
              class="board-canvas"
              :style="{
                width: extent.width + 'px',
                height: extent.height + 'px',
                transform: 'scale(' + zoom + ')',
              }"
            >
              <article
                v-for="c in board.canvas.cards"
                :key="c.id"
                class="board-card"
                :class="[c.type, { selected: selected === c.id }]"
                :style="{ left: c.x + 'px', top: c.y + 'px' }"
                @click="selected = c.id"
              >
                <header>
                  <button
                    class="card-move"
                    :aria-label="'Move ' + c.title + ' with arrow keys or drag'"
                    @pointerdown="down($event, c)"
                    @pointermove="move"
                    @pointerup="moving = undefined"
                    @pointercancel="moving = undefined"
                    @keydown="keyboard($event, c)"
                  >
                    <Move :size="14" /></button
                  ><strong>{{ c.title || c.type }}</strong
                  ><button class="text-button" @click.stop="selected = c.id">Edit</button>
                </header>
                <div v-if="c.type === 'note' || c.type === 'document'" class="card-text">
                  {{ c.text || 'Select Edit to add your ideas…' }}
                </div>
                <div v-if="c.type === 'image'">
                  <img v-if="c.url" :src="c.url" :alt="c.title" />
                  <div v-else class="media-placeholder">
                    <Image :size="32" /><span>Select Edit to upload an image</span>
                  </div>
                </div>
                <div v-if="c.type === 'media'">
                  <iframe
                    v-if="videoEmbed(c.url)"
                    :src="videoEmbed(c.url)"
                    :title="c.title || 'Video reference'"
                    loading="lazy"
                    referrerpolicy="no-referrer"
                    allowfullscreen
                    sandbox="allow-scripts allow-same-origin allow-presentation"
                  />
                  <div v-else class="media-placeholder">
                    <Video :size="32" /><span>Video or reference link</span>
                  </div>
                  <a
                    v-if="c.url"
                    :href="c.url"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="media-link"
                    >Open reference ↗</a
                  >
                </div>
                <div v-if="c.type === 'table'" class="card-table-wrap">
                  <table class="sheet-preview">
                    <tbody>
                      <tr v-for="(r, i) in c.rows" :key="i">
                        <td v-for="(_, j) in r" :key="j">{{ cellValue(c.rows, i, j) }}</td>
                      </tr>
                    </tbody>
                  </table>
                </div>
                <router-link
                  v-if="c.task"
                  class="board-task-tag"
                  :to="{ path: '/projects/' + board.project, query: { task: c.task } }"
                  >↗ {{ label(c.task) }}</router-link
                >
              </article>
              <div v-if="!board.canvas.cards.length" class="canvas-welcome">
                <StickyNote :size="38" />
                <h3>Start with an idea</h3>
                <p>Add a note, reference image, script, or planning table above.</p>
              </div>
            </div>
          </div>
        </div>
        <aside v-if="card" class="board-inspector">
          <header class="section-heading">
            <h3>
              {{
                card.type === 'document'
                  ? 'Script document'
                  : card.type === 'table'
                    ? 'Planning sheet'
                    : 'Card details'
              }}
            </h3>
            <button class="icon-button" aria-label="Close card editor" @click="selected = ''">
              <X :size="18" />
            </button>
          </header>
          <fieldset :disabled="!writable || busy" @input="dirty = true" @change="dirty = true">
            <label>Title<input v-model="card.title" maxlength="200" /></label
            ><label
              >Tag a task<select v-model="card.task">
                <option value="">No task tag</option>
                <option v-for="t in tasks" :key="t.name" :value="t.name">{{ t.subject }}</option>
              </select></label
            ><template v-if="card.type === 'note' || card.type === 'document'"
              ><div v-if="card.type === 'document'" class="inline-actions document-tools">
                <button type="button" class="button" @click="docInsert('\n\nHEADING\n')">
                  Heading</button
                ><button type="button" class="button" @click="docInsert('\n• ')">Bullet</button
                ><button
                  type="button"
                  class="button"
                  @click="docInsert('\n\nScene:\nVisual:\nVoiceover:\n')"
                >
                  Scene
                </button>
              </div>
              <label
                >{{ card.type === 'document' ? 'Script / project document' : 'Note'
                }}<textarea
                  v-model="card.text"
                  :rows="card.type === 'document' ? 20 : 9"
                  maxlength="30000"
                /></label
              ><span class="small muted"
                >{{ card.text.split(/\s+/).filter(Boolean).length }} words · plain text · saved with
                this board</span
              ></template
            ><template v-if="card.type === 'media'"
              ><label
                >Video or reference URL<input
                  v-model="card.url"
                  type="url"
                  placeholder="https://www.youtube.com/watch?v=…"
              /></label>
              <p class="helper-text">
                YouTube and Vimeo links embed a player. Other HTTPS links open as references.
                External video providers receive playback requests.
              </p></template
            ><template v-if="card.type === 'image'"
              ><label class="photo-upload"
                ><Image :size="17" />Upload image<input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  aria-label="Upload board image"
                  @change="photo"
              /></label>
              <p class="helper-text">
                Private project attachment · JPEG, PNG, WebP · 8 MB maximum. Save the board after
                uploading.
              </p></template
            ><template v-if="card.type === 'table'"
              ><p class="helper-text">
                Cell references A1–L50, arithmetic, SUM, AVERAGE, MIN and MAX ranges. Example:
                =SUM(B2:B4). Edit raw cells below; the board shows calculated values.
              </p>
              <div class="sheet-editor">
                <table>
                  <thead>
                    <tr>
                      <th></th>
                      <th v-for="(_, j) in card.rows[0]" :key="j">
                        {{ String.fromCharCode(65 + j) }}
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="(r, i) in card.rows" :key="i">
                      <th>{{ i + 1 }}</th>
                      <td v-for="(_, j) in r" :key="j">
                        <input
                          v-model="r[j]"
                          :aria-label="'Cell ' + String.fromCharCode(65 + j) + (i + 1)"
                          maxlength="1000"
                        />
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div class="inline-actions">
                <button class="button" :disabled="card.rows.length >= 50" @click="row">
                  Add row</button
                ><button class="button" :disabled="card.rows[0]!.length >= 12" @click="column">
                  Add column
                </button>
              </div></template
            >
            <div class="form-grid">
              <label
                >Position X<input
                  v-model.number="card.x"
                  type="number"
                  min="0"
                  max="10000" /></label
              ><label
                >Position Y<input v-model.number="card.y" type="number" min="0" max="10000"
              /></label>
            </div>
            <button class="text-button" @click="removeCard">Remove card</button>
          </fieldset>
          <p class="helper-text">
            Move cards by dragging their handle or using its arrow keys. Project permissions control
            access. Reload to see another member’s saved changes.
          </p>
        </aside>
      </div>
      <p class="helper-text">
        This board saves whole versions with conflict checks. Simultaneous live editing, advanced
        document formatting, and full Google Sheets compatibility are not available.
      </p></template
    >
    <div v-else class="ops-empty">
      <StickyNote :size="42" />
      <h2>A shared space for the whole plan</h2>
      <p>Open a saved board or create one attached to a project or task.</p>
    </div>
    <OperationForm
      v-if="form"
      kind="board"
      :project="project || undefined"
      :task="typeof route.query.task === 'string' ? route.query.task : undefined"
      @close="form = false"
      @saved="created"
    />
  </div>
</template>
