<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { X } from '@lucide/vue'
import { api, session } from '../api'
import { today } from '../domain'
const emit = defineEmits<{ close: []; created: [name: string] }>()
const dialog = ref<HTMLDialogElement>(),
  busy = ref(false),
  error = ref('')
const data = ref({
  project_name: '',
  company: session.company || session.boot?.companies[0]?.name || '',
  customer: null as string | null,
  notes: '',
  expected_start_date: today(),
  expected_end_date: '',
})
onMounted(() => dialog.value?.showModal())
async function submit() {
  busy.value = true
  error.value = ''
  try {
    const p = await api.createProject(data.value)
    emit('created', p.name)
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <dialog ref="dialog" class="modal" @cancel.prevent="!busy && emit('close')">
    <form @submit.prevent="submit">
      <header class="dialog-heading">
        <h2>New project</h2>
        <button
          type="button"
          class="icon-button"
          aria-label="Close new project"
          :disabled="busy"
          @click="emit('close')"
        >
          <X :size="20" />
        </button>
      </header>
      <p class="muted">Give your team a clear place to start.</p>
      <p><RouterLink to="/planner" @click="emit('close')">Start from a default project and task template</RouterLink></p>
      <label
        >Project name<input
          v-model="data.project_name"
          required
          maxlength="140"
          autofocus
          placeholder="e.g. Warehouse CCTV installation"
      /></label>
      <div class="form-grid">
        <label
          >Company<select v-model="data.company" required>
            <option v-for="c in session.boot?.companies" :key="c.name">{{ c.name }}</option>
          </select></label
        ><label
          >Customer<select v-model="data.customer">
            <option :value="null">Internal project</option>
            <option v-for="c in session.boot?.customers" :key="c.name" :value="c.name">
              {{ c.customer_name }}
            </option>
          </select></label
        ><label>Start date<input v-model="data.expected_start_date" type="date" required /></label
        ><label
          >Due date<input
            v-model="data.expected_end_date"
            type="date"
            :min="data.expected_start_date"
        /></label>
      </div>
      <label
        >Description<textarea
          v-model="data.notes"
          rows="3"
          maxlength="5000"
          placeholder="What will this project deliver?"
        ></textarea>
      </label>
      <p v-if="error" role="alert" class="error-box">{{ error }}</p>
      <footer class="dialog-footer">
        <button type="button" class="button" :disabled="busy" @click="emit('close')">Cancel</button
        ><button class="button primary" :disabled="busy || !data.company">
          {{ busy ? 'Creating…' : 'Create project' }}
        </button>
      </footer>
    </form>
  </dialog>
</template>
