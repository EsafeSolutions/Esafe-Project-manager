<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Sparkles, ArrowRight, ClipboardList, Trash2, Plus } from '@lucide/vue'
import { api, isPreview, session } from '../api'
import { projectTemplates } from '../projectTemplates'
import type { Draft } from '../types'
import { today, validatePlan } from '../domain'
const templateId = ref('')
function selectTemplate() {
  const selected = projectTemplates.find((t) => t.id === templateId.value)
  if (selected) {
    brief.value = `${selected.title}\n${selected.summary}`
    engine.value = 'Template'
  }
}
const brief = ref(''),
  start = ref(today()),
  company = ref(session.company || session.boot?.companies[0]?.name || ''),
  engine = ref<'Template' | 'OpenAI'>(session.boot?.ai_enabled ? 'OpenAI' : 'Template'),
  draft = ref<Draft>(),
  busy = ref(false),
  applying = ref(false),
  error = ref(''),
  router = useRouter()
const validation = computed(() => (draft.value ? validatePlan(draft.value.plan) : null))
const hours = computed(
  () => draft.value?.plan.tasks.reduce((sum, t) => sum + (Number(t.hours) || 0), 0) ?? 0,
)
async function generate() {
  busy.value = true
  error.value = ''
  try {
    draft.value = await api.preview(brief.value, start.value, company.value, engine.value, templateId.value)
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
async function apply() {
  if (!draft.value || validation.value) return
  applying.value = true
  error.value = ''
  try {
    const result = await api.apply(draft.value.name, JSON.parse(JSON.stringify(draft.value.plan)))
    await router.push(`/projects/${result.project}`)
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    applying.value = false
  }
}
function removeTask(id: string) {
  if (!draft.value) return
  draft.value.plan.tasks = draft.value.plan.tasks.filter((t) => t.id !== id)
  for (const t of draft.value.plan.tasks) t.depends_on = t.depends_on.filter((dep) => dep !== id)
}
function addTask() {
  if (!draft.value) return
  draft.value.plan.tasks.push({
    id: crypto.randomUUID().slice(0, 8),
    title: '',
    section: 'Delivery',
    hours: 1,
    start_date: draft.value.plan.start_date,
    due_date: draft.value.plan.start_date,
    depends_on: [],
  })
}
</script>
<template>
  <div class="page planner-page">
    <div class="page-heading">
      <div>
        <h1>AI Planner</h1>
        <p>A clear brief. A practical plan. Your final say.</p>
      </div>
      <span class="status-badge" :class="session.boot?.ai_enabled ? 'success' : 'neutral'"
        ><i></i>{{ session.boot?.ai_enabled ? 'AI connected' : 'Template mode' }}</span
      >
    </div>
    <div v-if="error" class="error-box" role="alert">{{ error }}</div>
    <div class="planner-layout">
      <section class="planner-input">
        <h2>What are we delivering?</h2>
        <p class="muted">
          Describe the outcome, scope, constraints and anything your team needs to know.
        </p>
        <form @submit.prevent="generate">
          <label>Default project template<select v-model="templateId" :disabled="busy || applying" @change="selectTemplate">
            <option value="">Custom / generic plan</option>
            <option v-for="item in projectTemplates" :key="item.id" :value="item.id">{{ item.title }}</option>
          </select></label>
          <label
            >Project brief<textarea
              v-model="brief"
              required
              minlength="12"
              maxlength="12000"
              rows="8"
              placeholder="Plan a warehouse CCTV installation with 32 cameras. Include a site survey, procurement, installation, testing, customer training and handover."
            ></textarea>
          </label>
          <div class="form-grid">
            <label>Start date<input type="date" v-model="start" required /></label
            ><label
              >Company<select v-model="company" required>
                <option v-for="c in session.boot?.companies" :key="c.name">{{ c.name }}</option>
              </select></label
            >
          </div>
          <label
            >Planning engine<select v-model="engine">
              <option value="Template">Template draft · no AI required</option>
              <option value="OpenAI" :disabled="!session.boot?.ai_enabled">
                OpenAI · {{ session.boot?.ai_enabled ? 'connected' : 'not configured' }}
              </option>
            </select></label
          >
          <p class="helper-text" v-if="engine === 'Template'">
            This creates a starter plan from your selected template. Review the scope, effort and dates
            before creating your project.
          </p>
          <p class="helper-text" v-else>
            Your brief and start date will be sent to OpenAI. The result is a proposal; capacity and
            holidays are not checked.
          </p>
          <button
            class="button primary full-width"
            :disabled="busy || applying || !company || !session.boot?.can_create_project"
          >
            <Sparkles :size="18" />{{
              busy ? 'Preparing draft…' : draft ? 'Generate a new draft' : 'Generate draft'
            }}
          </button>
        </form>
        <div class="planner-note">
          <ClipboardList :size="20" />
          <p>
            No project or task is created until you review the draft and select
            <strong>Create project</strong>.
          </p>
        </div>
        <a
          v-if="session.boot?.can_manage_settings && !isPreview"
          class="text-link"
          href="/app/esafe-settings"
          >Configure AI in ESAFE Settings<ArrowRight :size="15"
        /></a>
      </section>
      <section class="plan-preview" aria-live="polite">
        <template v-if="!draft"
          ><div class="plan-empty">
            <span class="empty-spark"><Sparkles :size="30" /></span>
            <h2>Your plan takes shape here</h2>
            <p>Review phases, tasks, effort and dependencies before anything is created.</p>
            <div class="preview-steps">
              <span>1 <strong>Describe</strong></span
              ><span>2 <strong>Review</strong></span
              ><span>3 <strong>Create</strong></span>
            </div>
          </div></template
        ><template v-else>
          <header class="preview-heading">
            <div>
              <h2>Review your draft</h2>
              <p>
                {{
                  draft.engine === 'Template'
                    ? 'Template draft · not AI generated'
                    : 'AI-generated draft'
                }}
                · {{ draft.plan.tasks.length }} tasks · {{ hours }}h proposed
              </p>
            </div>
          </header>
          <label>Project title<input v-model="draft.plan.title" maxlength="140" required /></label>
          <div class="form-grid">
            <label
              >Project start<input v-model="draft.plan.start_date" type="date" required
            /></label>
          </div>
          <label
            >Summary<textarea v-model="draft.plan.summary" rows="3" maxlength="5000"></textarea>
          </label>
          <details class="assumptions" open>
            <summary>Assumptions to review</summary>
            <ul>
              <li v-for="(item, i) in draft.plan.assumptions" :key="i">{{ item }}</li>
            </ul>
          </details>
          <div v-for="(task, index) in draft.plan.tasks" :key="task.id" class="plan-task">
            <header>
              <span>Task {{ index + 1 }}</span
              ><button
                class="icon-button"
                :aria-label="`Remove task ${index + 1}`"
                :disabled="applying"
                @click="removeTask(task.id)"
              >
                <Trash2 :size="16" />
              </button>
            </header>
            <label :for="`title-${task.id}`">Task title</label
            ><input :id="`title-${task.id}`" v-model="task.title" maxlength="140" required />
            <div class="form-grid">
              <label>Phase<input v-model="task.section" maxlength="100" required /></label
              ><label
                >Effort (hours)<input
                  v-model.number="task.hours"
                  type="number"
                  min="0"
                  max="10000"
                  step="0.25" /></label
              ><label>Start<input v-model="task.start_date" type="date" /></label
              ><label>Due<input v-model="task.due_date" type="date" /></label>
            </div>
            <label
              >Depends on<select
                multiple
                v-model="task.depends_on"
                :aria-label="`Dependencies for task ${index + 1}`"
              >
                <option
                  v-for="other in draft.plan.tasks.filter((t) => t.id !== task.id)"
                  :key="other.id"
                  :value="other.id"
                >
                  {{ other.title || 'Untitled task' }}
                </option>
              </select></label
            >
            <p class="helper-text">Use Ctrl or ⌘ to select multiple prerequisites.</p>
          </div>
          <button
            class="button"
            :disabled="draft.plan.tasks.length >= 80 || applying"
            @click="addTask"
          >
            <Plus :size="16" />Add task
          </button>
          <p v-if="validation" class="error-box" role="alert">{{ validation }}</p>
          <footer class="plan-footer">
            <span class="muted small"
              >Creates one project and its tasks. Draft estimates need your review.</span
            ><button
              class="button primary"
              :disabled="!!validation || applying || busy"
              @click="apply"
            >
              {{ applying ? 'Creating project…' : 'Create project' }}<ArrowRight :size="17" />
            </button>
          </footer>
        </template>
      </section>
    </div>
  </div>
</template>
