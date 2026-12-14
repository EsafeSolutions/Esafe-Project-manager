<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { CalendarDays } from '@lucide/vue'
import { calendarApi, type CalendarStatus, type CalendarLink } from '../calendarApi'
import { isPreview } from '../api'
const props = withDefaults(defineProps<{ tasks: string[]; compact?: boolean }>(), {
  compact: false,
})
const state = ref<CalendarStatus>(),
  busy = ref(false),
  error = ref(''),
  notice = ref(''),
  showLinks = ref(false),
  links = ref<CalendarLink[]>([]),
  selectedLinks = ref<CalendarLink[]>([]),
  start = ref(0),
  hasMore = ref(false),
  confirmDisconnect = ref(false),
  removeTask = ref('')
async function load() {
  state.value = await calendarApi.status()
  await loadSelected()
  if (showLinks.value) {
    const result = await calendarApi.links(start.value)
    links.value = result.links
    hasMore.value = result.has_more
  }
}
async function action(work?: () => Promise<unknown>, message = '') {
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    if (work) await work()
    notice.value = message
    await load()
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
async function connect() {
  await action(async () => {
    const result = await calendarApi.connect()
    if (result.url) window.location.assign(result.url)
  })
}
async function page(delta: number) {
  start.value = Math.max(0, start.value + delta)
  await action()
}
function toggleLinks() {
  showLinks.value = !showLinks.value
  void action()
}
function disconnectCalendar() {
  void action(async () => {
    await calendarApi.disconnect()
    confirmDisconnect.value = false
    showLinks.value = false
  }, 'Calendar disconnected. Existing Google entries were kept.')
}
function removeEvent() {
  void action(async () => {
    await calendarApi.unlink(removeTask.value)
    removeTask.value = ''
  }, 'Calendar event removed.')
}
onMounted(() => void action())
let request = 0
async function loadSelected() {
  const current = ++request
  try {
    const result = state.value?.connected ? await calendarApi.taskStatus(props.tasks) : []
    if (current === request) selectedLinks.value = result
  } catch (e) {
    if (current === request) error.value = (e as Error).message
  }
}
watch(() => props.tasks, loadSelected)
</script>
<template>
  <section class="calendar-tools" :class="{ compact }" aria-label="Personal Google Calendar">
    <div class="inline-actions">
      <CalendarDays :size="19" /><strong>Personal Google Calendar</strong>
      <span class="small muted" v-if="state?.connected">{{ state.email }}</span>
    </div>
    <p class="helper-text" v-if="isPreview">
      Preview connection · sample data only. No Google account is accessed.
    </p>
    <p class="helper-text">
      Choose tasks to add as private all-day events in your primary Google Calendar. ESAFE keeps
      their titles, status and dates updated. Google edits do not change ERPNext tasks.
    </p>
    <p v-if="compact" class="helper-text">
      Uses saved task dates. Save any task edits before adding or updating its calendar event.
    </p>
    <div v-if="error" class="error-box" role="alert">
      {{ error }}
      <button type="button" class="button" :disabled="busy" @click="action()">Retry</button>
    </div>
    <p v-if="notice" class="helper-text" role="status">{{ notice }}</p>
    <template v-if="state && !state.configured">
      <p class="helper-text">
        An administrator must enable Google Calendar and enter OAuth credentials in ESAFE Settings.
      </p>
      <a
        v-if="state.can_manage_settings"
        class="button"
        href="/app/esafe-settings"
        target="_blank"
        rel="noopener noreferrer"
        >Open ESAFE Settings ↗</a
      >
      <p class="small muted">
        Authorized redirect URI: <code>{{ state.redirect_uri }}</code>
      </p>
      <button
        v-if="state.connected"
        type="button"
        class="button"
        :disabled="busy"
        @click="disconnectCalendar"
      >
        Disconnect my calendar (keep Google events)
      </button>
    </template>
    <div class="inline-actions" v-else-if="state && !state.connected">
      <button type="button" class="button" :disabled="busy" @click="connect">
        {{ isPreview ? 'Preview calendar connection' : 'Connect Google Calendar' }}
      </button>
    </div>
    <template v-else-if="state?.connected">
      <div class="inline-actions">
        <button
          type="button"
          class="button primary"
          :disabled="busy || !tasks.length || tasks.length > 50"
          @click="
            action(
              () => calendarApi.link(tasks),
              isPreview
                ? 'Preview links saved. No Google events created.'
                : 'Tasks queued for Google Calendar. Refresh to see their sync status.',
            )
          "
        >
          {{ compact ? 'Add / update this task' : `Add / update selected (${tasks.length})` }}
        </button>
        <button
          v-if="compact && selectedLinks.length"
          type="button"
          class="button"
          :disabled="busy"
          @click="removeTask = tasks[0]!"
        >
          Remove from my calendar
        </button>
        <button type="button" class="button" :disabled="busy" @click="toggleLinks">
          {{ showLinks ? 'Hide linked tasks' : 'Manage linked tasks' }}
        </button>
        <button type="button" class="text-button" :disabled="busy" @click="connect">
          Reconnect
        </button>
        <button
          type="button"
          class="text-button"
          :disabled="busy"
          @click="confirmDisconnect = !confirmDisconnect"
        >
          Disconnect
        </button>
      </div>
      <p v-if="!compact && !tasks.length" class="helper-text">
        Select up to 50 tasks below, then add them to your calendar. Tasks need a start or due date.
      </p>
      <p v-for="link in selectedLinks" :key="link.task" class="helper-text">
        {{ compact ? 'This task' : link.task }} · {{ link.sync_status
        }}<span v-if="link.last_error"> · {{ link.last_error }}</span>
      </p>
      <div v-if="confirmDisconnect" class="calendar-confirm">
        <p>
          Disconnect and stop all task updates? Existing Google events will remain. Remove
          individual links first to delete their events. You can also revoke access in your Google
          account.
        </p>
        <button type="button" class="button" :disabled="busy" @click="disconnectCalendar">
          Disconnect my calendar
        </button>
        <button type="button" class="text-button" @click="confirmDisconnect = false">
          Keep connected
        </button>
      </div>
      <div v-if="removeTask" class="calendar-confirm">
        <p>
          Remove this ESAFE event from your personal Google Calendar? The ERPNext task stays
          available.
        </p>
        <button type="button" class="button" :disabled="busy" @click="removeEvent">
          Remove calendar event
        </button>
        <button type="button" class="text-button" @click="removeTask = ''">Keep event</button>
      </div>
      <div v-if="showLinks" class="calendar-link-list">
        <div class="inline-actions">
          <strong>My linked tasks</strong>
          <button
            type="button"
            class="button"
            :disabled="busy"
            @click="action(() => calendarApi.sync(), 'Calendar refresh queued.')"
          >
            Sync now
          </button>
          <button type="button" class="button" :disabled="busy" @click="action()">
            Refresh status
          </button>
        </div>
        <p v-if="!links.length" class="helper-text">No tasks linked yet.</p>
        <article v-for="link in links" :key="link.task" class="calendar-linked-task">
          <div>
            <strong>{{ link.subject }}</strong>
            <p class="small muted">
              {{ link.sync_status
              }}<span v-if="link.last_synced"> · Last synced {{ link.last_synced }}</span
              ><span v-if="link.last_error"> · {{ link.last_error }}</span>
            </p>
          </div>
          <button
            type="button"
            class="text-button"
            :disabled="busy"
            @click="removeTask = link.task"
          >
            Remove event
          </button>
        </article>
        <div class="inline-actions">
          <button type="button" class="button" :disabled="busy || !start" @click="page(-50)">
            Previous links
          </button>
          <span class="small muted">Page {{ Math.floor(start / 50) + 1 }}</span>
          <button type="button" class="button" :disabled="busy || !hasMore" @click="page(50)">
            Next links
          </button>
        </div>
      </div>
    </template>
  </section>
</template>
