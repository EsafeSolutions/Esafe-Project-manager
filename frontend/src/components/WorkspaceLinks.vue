<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { FolderOpen, ExternalLink } from '@lucide/vue'
import { operations } from '../operationsApi'
const props = defineProps<{ project: string; task?: string }>(),
  url = ref(''),
  modified = ref(''),
  editable = ref(false),
  editing = ref(false),
  busy = ref(false),
  error = ref('')
const emit = defineEmits<{ updated: [modified: string] }>()
async function load() {
  try {
    const r = await operations.drive(props.task ? 'Task' : 'Project', props.task || props.project)
    url.value = r.url
    modified.value = r.modified
    editable.value = r.can_write
  } catch (e) {
    error.value = (e as Error).message
  }
}
async function save() {
  busy.value = true
  error.value = ''
  try {
    await operations.saveDrive(
      props.task ? 'Task' : 'Project',
      props.task || props.project,
      url.value,
      modified.value,
    )
    editing.value = false
    await load()
    emit('updated', modified.value)
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
const query = { project: props.project, ...(props.task ? { task: props.task } : {}) }
onMounted(load)
function cancel() {
  editing.value = false
  void load()
}
</script>
<template>
  <section class="workspace-links">
    <div v-if="project" class="inline-actions">
      <router-link :to="{ path: '/schedule', query }">Schedule</router-link
      ><router-link :to="{ path: '/appointments', query }">Appointments</router-link
      ><router-link :to="{ path: '/checklists', query }">Checklists</router-link
      ><router-link :to="{ path: '/boards', query }">Planning boards</router-link
      ><router-link :to="{ path: '/marketing', query }">Social posts</router-link>
    </div>
    <div class="drive-link">
      <a v-if="url && !editing" :href="url" target="_blank" rel="noopener noreferrer"
        ><FolderOpen :size="16" />Open Drive folder<ExternalLink :size="13" /></a
      ><button
        v-if="editable && !editing"
        type="button"
        class="text-button"
        @click="editing = true"
      >
        {{ url ? 'Edit folder link' : 'Link Google Drive folder' }}</button
      ><template v-if="editing"
        ><label
          >Google Drive folder URL<input
            v-model="url"
            type="url"
            placeholder="https://drive.google.com/drive/folders/…" /></label
        ><button type="button" class="button" :disabled="busy" @click="save">Save link</button
        ><button type="button" class="text-button" :disabled="busy" @click="cancel">Cancel</button
        ><small class="helper-text"
          >Drive controls folder access. Clear the URL to remove this link.</small
        ></template
      >
    </div>
    <p v-if="error" class="error-box" role="alert">{{ error }}</p>
  </section>
</template>
