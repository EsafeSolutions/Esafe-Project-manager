<script setup lang="ts">
import { computed, ref } from 'vue'
import { ArrowRight, ArrowUpRight, Link2, ShieldCheck } from '@lucide/vue'
import { isPreview, session } from '../api'
import { integrationApi } from '../integrationApi'
import { customerError } from '../integrationPolicy'
import { today } from '../domain'
import type { HandoverTarget, Project, ProjectInput, SourceRecord, TaskInput } from '../types'
const props = defineProps<{ source: SourceRecord; projects: Project[] }>(),
  emit = defineEmits<{ converted: []; reload: [] }>()
const busy = ref(false),
  error = ref(''),
  approved = ref(false),
  result = ref<HandoverTarget & { already_linked: boolean }>()
const projectData = ref<ProjectInput>({
  project_name: (props.source.title + ' delivery').slice(0, 140),
  company: session.company || session.boot?.companies[0]?.name || '',
  customer: props.source.suggested_customer ?? null,
  notes: props.source.description ?? '',
  expected_start_date: today(),
  expected_end_date: null,
})
const projectName = ref('')
const taskData = ref<TaskInput>({
  subject: props.source.title.slice(0, 140),
  description: props.source.description ?? '',
  status: 'Open',
  priority: 'Medium',
  exp_start_date: null,
  exp_end_date: null,
  expected_time: 0,
  esafe_section: 'Support',
  esafe_owner: null,
})
const selectedProject = computed(() => props.projects.find((p) => p.name === projectName.value))
const candidateProjects = computed(() =>
  props.projects.filter(
    (p) =>
      p.status === 'Open' &&
      (!props.source.suggested_customer || p.customer === props.source.suggested_customer) &&
      (!props.source.customer_label || !!p.customer),
  ),
)
const linked = computed(() => result.value ?? props.source.link)
const problem = computed(() => {
  if (props.source.mapping_error) return props.source.mapping_error
  if (!props.source.eligible) return props.source.reason
  if (!props.source.can_convert)
    return 'You need write access to this source to authorize a handover.'
  if (props.source.kind === 'deal')
    return !session.boot?.can_create_project
      ? 'You need permission to create ERPNext projects.'
      : customerError(props.source.suggested_customer, projectData.value.customer, true)
  if (!session.boot?.can_create_task) return 'You need permission to create ERPNext tasks.'
  if (!selectedProject.value) return 'Choose an open delivery project.'
  return customerError(
    props.source.suggested_customer,
    selectedProject.value.customer,
    !!props.source.customer_label,
  )
})
const targetRoute = (target: HandoverTarget) => ({
  path: `/projects/${target.project}`,
  query: target.target_type === 'Task' ? { task: target.target_name } : {},
})
const sourceUrl = computed(
  () =>
    `/app/${props.source.kind === 'deal' ? 'crm-deal' : 'hd-ticket'}/${encodeURIComponent(props.source.name)}`,
)
async function submit() {
  if (problem.value || !approved.value) return
  busy.value = true
  error.value = ''
  try {
    result.value =
      props.source.kind === 'deal'
        ? await integrationApi.convertDeal(
            props.source.name,
            props.source.modified,
            projectData.value,
            approved.value,
          )
        : await integrationApi.convertTicket(
            props.source.name,
            props.source.modified,
            projectName.value,
            taskData.value,
            approved.value,
          )
    emit('converted')
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <section class="handover-review" :aria-label="`Review ${source.title}`">
    <header class="review-source-heading">
      <div>
        <span class="muted small"
          >{{ source.kind === 'deal' ? 'CRM deal' : 'Helpdesk ticket' }} · {{ source.name }}</span
        >
        <h2>{{ source.title }}</h2>
      </div>
      <a
        v-if="!isPreview"
        class="icon-button"
        :href="sourceUrl"
        target="_blank"
        rel="noopener"
        aria-label="Open source in Frappe Desk"
        ><ArrowUpRight :size="19"
      /></a>
    </header>
    <div class="review-source-meta">
      <span class="status-badge" :class="source.eligible ? 'success' : 'neutral'">{{
        source.status
      }}</span><span class="muted small">{{ source.customer_label || 'No source customer' }}</span>
    </div>
    <div v-if="linked" class="linked-outcome" role="status">
      <Link2 :size="24" /><template v-if="linked.restricted"
        ><h3>Delivery work is already linked</h3>
        <p>
          You cannot access its details, or the target is unavailable. Ask an authorized user to
          check the existing handover.
        </p></template
      ><template v-else
        ><h3>{{ result ? 'Handover complete' : 'Delivery work already linked' }}</h3>
        <p>{{ linked.title }}</p>
        <span class="status-badge neutral">{{ linked.target_type }} · {{ linked.status }}</span
        ><router-link :to="targetRoute(linked)" class="button primary"
          >{{ linked.target_type === 'Task' ? 'Open linked task' : 'Open project'
          }}<ArrowRight :size="17"
        /></router-link>
        <p class="helper-text">
          This source creates one primary delivery record. Repeated requests return the existing
          record.
        </p></template
      >
    </div>
    <template v-else
      ><p
        v-if="!source.eligible || !source.can_convert || source.mapping_error"
        class="error-box"
        role="alert"
      >
        {{ problem }}
      </p>
      <form v-else @submit.prevent="submit">
        <h3>{{ source.kind === 'deal' ? 'Review the new project' : 'Review the linked task' }}</h3>
        <template v-if="source.kind === 'deal'"
          ><label
            >Project name<input v-model="projectData.project_name" required maxlength="140"
          /></label>
          <div class="form-grid">
            <label
              >Company<select v-model="projectData.company" required>
                <option v-for="c in session.boot?.companies" :key="c.name">{{ c.name }}</option>
              </select></label
            ><label
              >ERPNext customer<select
                v-model="projectData.customer"
                required
                :disabled="!!source.suggested_customer"
              >
                <option :value="null">Choose customer</option>
                <option v-for="c in session.boot?.customers" :key="c.name" :value="c.name">
                  {{ c.customer_name }}
                </option>
                <option
                  v-if="
                    source.suggested_customer &&
                    !session.boot?.customers.some((c) => c.name === source.suggested_customer)
                  "
                  :value="source.suggested_customer"
                >
                  {{ source.suggested_customer }}
                </option>
              </select></label
            ><label
              >Start date<input
                type="date"
                v-model="projectData.expected_start_date"
                required /></label
            ><label
              >Due date<input
                type="date"
                v-model="projectData.expected_end_date"
                :min="projectData.expected_start_date ?? undefined"
            /></label>
          </div>
          <p class="helper-text">
            {{
              source.suggested_customer
                ? 'Using the existing ERPNext customer mapping.'
                : 'No customer mapping was found. Select the correct existing ERPNext customer explicitly.'
            }}
            ESAFE does not create customer master records.
          </p>
          <label
            >Delivery scope<textarea
              v-model="projectData.notes"
              rows="5"
              maxlength="5000"
            ></textarea></label
        ></template>
        <template v-else
          ><label
            >Delivery project<select v-model="projectName" required>
              <option value="">Choose an open project</option>
              <option v-for="p in candidateProjects" :key="p.name" :value="p.name">
                {{ p.project_name }} · {{ p.customer || 'Internal' }} · {{ p.company }}
              </option>
            </select></label
          >
          <p v-if="!candidateProjects.length" class="helper-text">
            No matching open project is available in the first 100 accessible projects. Create or
            reopen a project with the correct customer, then reload.
          </p>
          <p v-if="selectedProject" class="helper-text">
            Confirm this ticket belongs to
            {{ selectedProject.customer || 'this internal project' }} in
            {{ selectedProject.company }}.
            {{
              source.suggested_customer
                ? 'The mapped customer must match.'
                : 'Customer ownership is being explicitly reviewed.'
            }}
          </p>
          <label>Task name<input v-model="taskData.subject" required maxlength="140" /></label>
          <div class="form-grid">
            <label
              >Owner<select v-model="taskData.esafe_owner">
                <option :value="null">Unassigned</option>
                <option v-for="u in session.boot?.users" :key="u.name" :value="u.name">
                  {{ u.full_name || u.name }}
                </option>
              </select></label
            ><label
              >Priority<select v-model="taskData.priority">
                <option>Low</option>
                <option>Medium</option>
                <option>High</option>
                <option>Urgent</option>
              </select></label
            ><label>Start date<input type="date" v-model="taskData.exp_start_date" /></label
            ><label
              >Due date<input
                type="date"
                v-model="taskData.exp_end_date"
                :min="taskData.exp_start_date ?? undefined" /></label
            ><label
              >Estimated hours<input
                type="number"
                v-model.number="taskData.expected_time"
                min="0"
                max="10000"
                step="0.25"
                required
            /></label>
          </div>
          <label
            >Delivery scope<textarea
              v-model="taskData.description"
              rows="5"
              maxlength="5000"
            ></textarea></label
        ></template>
        <div class="handover-policy">
          <ShieldCheck :size="19" />
          <p>
            {{
              source.kind === 'deal'
                ? 'The deal stays in CRM. This creates an ERPNext project and an auditable source link.'
                : 'Helpdesk keeps the ticket, customer conversation and SLA. Creating or completing this task does not resolve the ticket.'
            }}
          </p>
        </div>
        <label class="approval-label"
          ><input type="checkbox" v-model="approved" /><span
            >I confirm the customer, destination and scope. This scope may be visible to delivery
            collaborators; private source notes and messages are not copied.</span
          ></label
        >
        <p v-if="problem" class="helper-text">{{ problem }}</p>
        <p v-if="error" class="error-box" role="alert">
          {{ error
          }}<button type="button" class="button" :disabled="busy" @click="emit('reload')">
            Reload source
          </button>
        </p>
        <button
          class="button primary full-width"
          :disabled="
            busy || !approved || !!problem || (source.kind === 'deal' && !projectData.company)
          "
        >
          {{
            busy
              ? 'Creating delivery work…'
              : source.kind === 'deal'
                ? 'Convert deal to project'
                : 'Create linked task'
          }}<ArrowRight :size="17" />
        </button></form
    ></template>
  </section>
</template>
