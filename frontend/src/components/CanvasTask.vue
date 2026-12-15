<script setup lang="ts">
import { ref, watch } from 'vue'
import { api } from '../api'
import type { Task, TaskInput } from '../types'
const props = defineProps<{ task: Task; writable: boolean }>()
const emit = defineEmits<{ saved: [task: Task]; saving: [value: boolean] }>()
const editing = ref(false), busy = ref(false), error = ref(''), draft = ref<TaskInput>(), original = ref<Task>()
const statuses: Task['status'][] = ['Open', 'Working', 'Pending Review', 'Overdue', 'Template', 'Completed', 'Cancelled']
function edit() { original.value = { ...props.task }; draft.value = { ...props.task }; editing.value = true; error.value = '' }
watch(() => props.task.name, () => { editing.value = false; error.value = '' })
async function save() {
  if (!props.writable || !draft.value || !original.value || busy.value) return
  busy.value = true; emit('saving', true); error.value = ''
  try { const saved = await api.saveTask(original.value.project, draft.value, original.value); emit('saved', saved); editing.value = false }
  catch (e) { error.value = (e as Error).message }
  finally { busy.value = false; emit('saving', false) }
}
</script>
<template>
  <div class="canvas-project-task" @pointerdown.stop @keydown.stop>
    <template v-if="!editing">
      <h3>{{ task.subject }}</h3>
      <div class="task-live-meta"><span>{{ task.status }}</span><span>{{ task.priority }}</span></div>
      <p>{{ task.description || 'No description' }}</p>
      <small>Owner: {{ task.esafe_owner || 'Unassigned' }} · Due: {{ task.exp_end_date || 'Not set' }}</small>
      <button v-if="writable" class="text-button" @click="edit">Edit project task</button>
    </template>
    <form v-else-if="draft" @submit.prevent="save">
      <fieldset :disabled="busy || !writable">
        <label>Task title<input v-model="draft.subject" maxlength="140" required /></label>
        <label>Status<select v-model="draft.status"><option v-for="s in statuses" :key="s">{{ s }}</option></select></label>
        <label>Priority<select v-model="draft.priority"><option v-for="p in ['Low', 'Medium', 'High', 'Urgent']" :key="p">{{ p }}</option></select></label>
        <label>Description<textarea v-model="draft.description" maxlength="5000" rows="3" /></label>
        <label>Due date<input v-model="draft.exp_end_date" type="date" /></label>
        <div class="inline-actions"><button class="button primary" type="submit">{{ busy ? 'Saving…' : 'Save task' }}</button><button type="button" class="button" @click="editing = false">Cancel</button></div>
      </fieldset>
      <p v-if="error" role="alert" class="error-box">{{ error }} Cancel and reopen to load the latest version.</p>
    </form>
  </div>
</template>
