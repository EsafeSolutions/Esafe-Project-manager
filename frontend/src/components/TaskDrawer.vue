<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { X, Save, CircleCheck } from '@lucide/vue'
import { projectTemplates } from '../projectTemplates'
import type { Task, TaskInput } from '../types'
import { api, session } from '../api'
import { statuses, statusLabel } from '../domain'
import HandoverLinks from './HandoverLinks.vue'
import WorkspaceLinks from './WorkspaceLinks.vue'
import CalendarTools from './CalendarTools.vue'
const props = defineProps<{ project: string; task?: Task }>(),
  emit = defineEmits<{ close: []; saved: [] }>()
const dialog = ref<HTMLDialogElement>(),
  busy = ref(false),
  error = ref('')
const revision = ref(props.task?.modified || '')
const allStatuses = [...statuses, 'Overdue' as const, 'Template' as const, 'Cancelled' as const]
const form = ref<TaskInput>({
  subject: props.task?.subject ?? '',
  status: props.task?.status ?? 'Open',
  priority: props.task?.priority ?? 'Medium',
  description: props.task?.description ?? '',
  exp_start_date: props.task?.exp_start_date?.slice(0, 10) ?? null,
  exp_end_date: props.task?.exp_end_date?.slice(0, 10) ?? null,
  expected_time: props.task?.expected_time ?? 0,
  esafe_section: props.task?.esafe_section ?? 'Delivery',
  esafe_owner: props.task?.esafe_owner ?? null,
})
const starter = ref('')
function applyStarter() {
  const [templateId, index] = starter.value.split(':')
  const group = projectTemplates.find((t) => t.id === templateId)
  const task = group?.tasks[Number(index)]
  if (!task) return
  form.value.subject = task.title
  form.value.esafe_section = task.section
  form.value.expected_time = task.hours
  form.value.description = `${group!.title}: ${task.title}. Record the outcome and acceptance evidence.`
}
onMounted(() => dialog.value?.showModal())
async function submit() {
  busy.value = true
  error.value = ''
  try {
    await api.saveTask(
      props.project,
      form.value,
      props.task ? { ...props.task, modified: revision.value } : undefined,
    )
    emit('saved')
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <dialog ref="dialog" class="drawer" @cancel.prevent="!busy && emit('close')">
    <form @submit.prevent="submit">
      <header class="dialog-heading">
        <span class="drawer-heading"
          ><CircleCheck :size="19" />{{ task ? 'Task details' : 'New task' }}</span
        ><button
          class="icon-button"
          type="button"
          aria-label="Close task"
          :disabled="busy"
          @click="emit('close')"
        >
          <X :size="21" />
        </button>
      </header>
      <HandoverLinks v-if="task && project" target-type="Task" :name="task.name" />
      <CalendarTools v-if="task" :tasks="[task.name]" compact />
      <WorkspaceLinks
        v-if="task"
        :project="project"
        :task="task.name"
        @updated="revision = $event"
      />
      <label v-if="!task">Default task template<select v-model="starter" @change="applyStarter">
        <option value="">Custom task</option>
        <optgroup v-for="group in projectTemplates" :key="group.id" :label="group.title">
          <option v-for="(item, index) in group.tasks" :key="index" :value="`${group.id}:${index}`">{{ item.title }}</option>
        </optgroup>
      </select></label>
      <label
        >Task name<input
          class="task-title-input"
          v-model="form.subject"
          required
          maxlength="140"
          placeholder="What needs to be done?"
          autofocus
      /></label>
      <div class="form-grid">
        <label
          >Status<select v-model="form.status">
            <option v-for="s in allStatuses" :value="s" :key="s">{{ statusLabel[s] }}</option>
          </select></label
        ><label
          >Priority<select v-model="form.priority">
            <option>Low</option>
            <option>Medium</option>
            <option>High</option>
            <option>Urgent</option>
          </select></label
        ><label
          >Owner<select v-model="form.esafe_owner">
            <option :value="null">Unassigned</option>
            <option v-for="u in session.boot?.users" :value="u.name" :key="u.name">
              {{ u.full_name || u.name }}
            </option>
            <option
              v-if="
                form.esafe_owner && !session.boot?.users.some((u) => u.name === form.esafe_owner)
              "
              :value="form.esafe_owner"
            >
              {{ form.esafe_owner }}
            </option>
          </select></label
        ><label>Section<input v-model="form.esafe_section" maxlength="100" required /></label
        ><label>Start date<input v-model="form.exp_start_date" type="date" /></label
        ><label
          >Due date<input
            v-model="form.exp_end_date"
            type="date"
            :min="form.exp_start_date ?? undefined" /></label
        ><label
          >Estimated hours<input
            v-model.number="form.expected_time"
            type="number"
            min="0"
            max="10000"
            step="0.25"
            required
        /></label>
      </div>
      <label
        >Description<textarea
          v-model="form.description"
          rows="6"
          maxlength="5000"
          placeholder="Add context and acceptance criteria…"
        ></textarea>
      </label>
      <p v-if="error" class="error-box" role="alert">{{ error }}</p>
      <footer class="dialog-footer">
        <button type="button" class="button" :disabled="busy" @click="emit('close')">Cancel</button
        ><button class="button primary" :disabled="busy">
          <Save :size="16" />{{ busy ? 'Saving…' : 'Save task' }}
        </button>
      </footer>
    </form>
  </dialog>
</template>
