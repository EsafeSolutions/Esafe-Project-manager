<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Plus, RefreshCw, Link2, MessageSquare, Building2 } from '@lucide/vue'
import { api, isPreview, session } from '../api'
import { operations } from '../operationsApi'
import {
  channels,
  social,
  type Channel,
  type SocialClient,
  type Workspace,
  type Connection,
  type Thread,
  type Message,
  type Template,
} from '../socialApi'
import type { Project } from '../types'
import type { OpRecord } from '../operationsTypes'
const route = useRoute(),
  router = useRouter()
const clients = ref<SocialClient[]>([]),
  projects = ref<Project[]>([]),
  posts = ref<OpRecord[]>([])
const selected = ref(typeof route.query.client === 'string' ? route.query.client : '')
const workspace = ref<Workspace>(),
  loading = ref(false),
  busy = ref(false),
  error = ref(''),
  notice = ref('')
const reconciledURL = ref<Record<string, string>>({})
const tab = ref('Connections'),
  editor = ref<HTMLDialogElement>(),
  whatsappDialog = ref<HTMLDialogElement>(),
  deliveryDialog = ref<HTMLDialogElement>()
const editing = ref<SocialClient>()
const draft = ref({
  title: '',
  company: '',
  customer: '',
  website: '',
  projects: [] as string[],
  members: [] as string[],
  enabled: 1,
})
const wa = ref({ phone: '', business: '', token: '' })
const delivery = ref({
  connection: '',
  post: '',
  run_at: '',
  mode: 'draft',
  privacy: '',
  consent: false,
  request_key: '',
})
const activeThread = ref<Thread>(),
  messages = ref<Message[]>([]),
  replyBody = ref(''),
  replyKey = ref(''),
  templateName = ref(''),
  templates = ref<Template[]>([])
const current = computed(() => clients.value.find((c) => c.name === selected.value))
const canCreate = computed(() => isPreview || session.boot?.can_manage_resources)
const canManage = computed(() => !!workspace.value?.can_manage)
const matchingProjects = computed(() =>
  projects.value.filter(
    (p) =>
      p.company === draft.value.company &&
      !!draft.value.customer &&
      p.customer === draft.value.customer,
  ),
)
const activeConnection = computed(() =>
  workspace.value?.connections.find((c) => c.name === delivery.value.connection),
)
const availablePosts = computed(() =>
  posts.value.filter(
    (p) =>
      current.value?.projects.includes(p.project) &&
      p.platform === activeConnection.value?.platform &&
      ['Ready', 'Scheduled'].includes(p.status),
  ),
)
const privacyOptions = computed<string[]>(
  () => activeConnection.value?.metrics?.data?.privacy_level_options || [],
)
const approvedTemplates = computed(() =>
  templates.value.filter((t) =>
    t.components.every(
      (c) => !c.text?.includes('{{') && c.type !== 'BUTTONS' && (!c.format || c.format === 'TEXT'),
    ),
  ),
)
const chosenTemplate = computed(() =>
  approvedTemplates.value.find((t) => t.name + ':' + t.language === templateName.value),
)
const threadConnection = computed(() =>
  workspace.value?.connections.find((c) => c.name === activeThread.value?.connection),
)
let loadId = 0,
  messageLoadId = 0
async function run(action: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    await action()
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
async function loadClients() {
  const result = await Promise.all([social.clients(), api.projects()])
  clients.value = result[0]
  projects.value = result[1]
  if (!clients.value.some((c) => c.name === selected.value && c.enabled))
    selected.value = clients.value.find((c) => c.enabled)?.name || ''
  await loadWorkspace()
}
async function loadWorkspace() {
  const id = ++loadId
  workspace.value = undefined
  activeThread.value = undefined
  messages.value = []
  templates.value = []
  messageLoadId++
  if (!selected.value) return
  loading.value = true
  try {
    const result = await Promise.all([social.workspace(selected.value), operations.list('post')])
    if (id === loadId) {
      workspace.value = result[0]
      posts.value = result[1]
    }
  } finally {
    if (id === loadId) loading.value = false
  }
}
async function switchClient() {
  error.value = ''
  notice.value = ''
  wa.value.token = ''
  await router.replace({ path: '/social-clients', query: { client: selected.value } })
  await run(loadWorkspace)
}
function editClient(client?: SocialClient) {
  editing.value = client
  draft.value = client
    ? {
        title: client.title,
        company: client.company,
        customer: client.customer || '',
        website: client.website || '',
        projects: [...client.projects],
        members: [...client.members],
        enabled: client.enabled,
      }
    : {
        title: '',
        company: session.company || session.boot?.companies[0]?.name || '',
        customer: '',
        website: '',
        projects: [],
        members: [session.boot?.user || ''],
        enabled: 1,
      }
  editor.value?.showModal()
}
async function saveClient() {
  await run(async () => {
    const result = await social.saveClient(draft.value, editing.value)
    selected.value = result.name
    editor.value?.close()
    await loadClients()
    notice.value = 'Client workspace saved.'
  })
}
async function connect(platform: Channel) {
  if (platform === 'WhatsApp') {
    wa.value = { phone: '', business: '', token: '' }
    whatsappDialog.value?.showModal()
    return
  }
  await run(async () => {
    const result = await social.connect(selected.value, platform)
    window.location.assign(result.url)
  })
}
async function saveWhatsApp() {
  await run(async () => {
    await social.whatsapp(selected.value, wa.value.phone, wa.value.business, wa.value.token)
    wa.value.token = ''
    whatsappDialog.value?.close()
    await loadWorkspace()
    notice.value = 'WhatsApp connected and webhook subscription requested.'
  })
}
async function connectionAction(
  connection: Connection,
  action: 'check' | 'discover' | 'disconnect',
) {
  await run(async () => {
    const result = await social[action](connection.name)
    workspace.value!.connections = workspace.value!.connections.map((c) =>
      c.name === result.name ? result : c,
    )
    if (result.last_error) error.value = result.last_error
    else
      notice.value =
        action === 'disconnect'
          ? 'Disconnected. Local credentials removed; provider consent can be revoked in the provider account settings.'
          : action === 'discover'
            ? 'Choose the account or property to bind to this client.'
            : 'Provider access checked.'
  })
}
async function choose(connection: Connection, resource: Connection['resources'][number]) {
  await run(async () => {
    await social.select(connection.name, resource.id, resource.parent)
    await loadWorkspace()
    notice.value = 'Resource connected to this client.'
  })
}
function providerFor(platform: Channel) {
  return ['Facebook', 'Instagram', 'WhatsApp'].includes(platform)
    ? 'Meta'
    : platform === 'TikTok'
      ? 'TikTok'
      : 'Google'
}
function configured(platform: Channel) {
  return workspace.value?.providers.find((p) => p.provider === providerFor(platform))?.configured
}
function openDelivery() {
  delivery.value = {
    connection:
      workspace.value?.connections.find(
        (c) => c.status === 'Connected' && !['Website', 'WhatsApp'].includes(c.platform),
      )?.name || '',
    post: '',
    run_at: '',
    mode: 'draft',
    privacy: '',
    consent: false,
    request_key: crypto.randomUUID(),
  }
  deliveryDialog.value?.showModal()
}
async function schedule() {
  await run(async () => {
    await social.schedule(
      delivery.value.connection,
      delivery.value.post,
      delivery.value.run_at,
      delivery.value.request_key,
      activeConnection.value?.platform === 'TikTok'
        ? {
            mode: delivery.value.mode,
            privacy_level: delivery.value.privacy,
            consent: delivery.value.consent,
          }
        : {},
    )
    deliveryDialog.value?.close()
    await loadWorkspace()
    notice.value = 'API delivery queued. The server worker will publish at the planned UTC time.'
  })
}
async function cancel(name: string) {
  await run(async () => {
    await social.cancel(name)
    await loadWorkspace()
  })
}
async function openThread(thread: Thread) {
  if (busy.value) return
  const id = ++messageLoadId
  activeThread.value = thread
  messages.value = []
  templates.value = []
  replyBody.value = ''
  replyKey.value = crypto.randomUUID()
  templateName.value = ''
  await run(async () => {
    const result = await Promise.all([
      social.messages(thread.name),
      workspace.value?.connections.find((c) => c.name === thread.connection)?.platform ===
      'WhatsApp'
        ? social.templates(thread.connection)
        : Promise.resolve([]),
    ])
    if (id === messageLoadId) {
      messages.value = result[0]
      templates.value = result[1]
    }
  })
}
async function updateThread() {
  if (!activeThread.value) return
  await run(async () => {
    const t = activeThread.value!
    await social.assign(t.name, t.assigned_to || '', t.state)
    notice.value = 'Conversation updated.'
  })
}
async function sendReply() {
  if (!activeThread.value) return
  await run(async () => {
    const template = chosenTemplate.value
    const body = template
      ? template.components
          .filter((c) => c.text)
          .map((c) => c.text)
          .join('\n')
      : replyBody.value
    const result = await social.reply(
      activeThread.value!.name,
      body,
      replyKey.value,
      template ? { name: template.name, language: template.language } : undefined,
    )
    messages.value = await social.messages(activeThread.value!.name)
    replyBody.value = ''
    replyKey.value = crypto.randomUUID()
    notice.value =
      result.delivery_status === 'Needs review' || result.delivery_status === 'Sending'
        ? 'Delivery is uncertain. Check the provider before sending again.'
        : 'Reply accepted by the provider. Refresh to see available delivery updates.'
  })
}
watch(
  () => draft.value.company,
  () => {
    draft.value.projects = draft.value.projects.filter((n) =>
      matchingProjects.value.some((p) => p.name === n),
    )
  },
)
watch(
  () => draft.value.customer,
  () => {
    draft.value.projects = draft.value.projects.filter((n) =>
      matchingProjects.value.some((p) => p.name === n),
    )
  },
)
watch(
  () => delivery.value.connection,
  () => {
    delivery.value.post = ''
    delivery.value.privacy = ''
    delivery.value.consent = false
  },
)
onMounted(() => run(loadClients))
</script>
<template>
  <div class="page operations-page clients-page">
    <div class="page-heading">
      <div>
        <div class="eyebrow">CLIENT WORKSPACES</div>
        <h1>Clients & channels</h1>
        <p>
          Connect each client’s accounts, check access, and manage publishing and conversations.
        </p>
      </div>
      <button v-if="canCreate" class="button primary" :disabled="busy" @click="editClient()">
        <Plus :size="17" />Add client
      </button>
    </div>
    <div v-if="isPreview" class="scope-note">
      Preview: client workspaces are saved in this browser. Live authorization, publishing,
      analytics, and messages require the installed HTTPS site.
    </div>
    <div v-if="error" class="error-box" role="alert">{{ error }}</div>
    <div v-if="notice" class="scope-note" role="status">{{ notice }}</div>
    <div class="ops-toolbar">
      <div class="inline-actions">
        <Building2 :size="18" /><select
          v-model="selected"
          aria-label="Client workspace"
          :disabled="busy || loading"
          @change="switchClient"
        >
          <option value="">Choose a client</option>
          <option v-for="c in clients.filter((c) => c.enabled)" :key="c.name" :value="c.name">
            {{ c.title }}
          </option></select
        ><button
          v-if="current && canManage"
          class="button"
          :disabled="busy"
          @click="editClient(current)"
        >
          Edit client
        </button>
      </div>
      <button class="button" :disabled="busy || loading" @click="run(loadClients)">
        <RefreshCw :size="15" />Refresh
      </button>
    </div>
    <div v-if="loading" class="loading-state">Loading client workspace…</div>
    <div v-else-if="!current" class="client-empty">
      <Building2 :size="32" />
      <h2>One workspace for every client</h2>
      <p>Add a client, choose the team and projects, then connect their channels.</p>
    </div>
    <template v-else-if="workspace">
      <div v-if="!current.customer" class="scope-note">
        This existing workspace needs an ERPNext Customer. Use Edit client to link it; no customer
        has been assigned automatically.
      </div>
      <div class="client-context">
        <strong>{{ current.title }}</strong><span
          >Customer:
          {{
            session.boot?.customers.find((c) => c.name === current?.customer)?.customer_name ||
            current.customer ||
            'Customer link required'
          }}</span
        ><span>{{ current.company }}</span
        ><a v-if="current.website" :href="current.website" target="_blank" rel="noopener noreferrer"
          >Website ↗</a
        ><span
          >{{ current.projects.length }} linked projects · {{ current.members.length }} team
          members</span
        >
      </div>
      <div class="ops-toolbar">
        <div class="tabs">
          <button
            v-for="v in ['Connections', 'Publishing', 'Inbox', 'Reports', 'Setup']"
            :key="v"
            :class="{ active: tab === v }"
            @click="tab = v"
          >
            {{ v }}
          </button>
        </div>
      </div>
      <section v-if="tab === 'Connections'">
        <div class="channel-connect-list">
          <article v-for="platform in channels" :key="platform">
            <div>
              <strong>{{ platform === 'Website' ? 'Website analytics' : platform }}</strong>
              <p>
                {{
                  platform === 'WhatsApp'
                    ? 'Cloud API number and business account'
                    : platform === 'Website'
                      ? 'GA4 properties and Search Console sites'
                      : platform === 'Google Business'
                        ? 'Business locations and local posts'
                        : 'Authorize and select a client account'
                }}
              </p>
            </div>
            <button
              v-if="canManage"
              class="button"
              :disabled="busy || isPreview || !configured(platform)"
              @click="connect(platform)"
            >
              <Link2 :size="15" />Connect</button
            ><span v-if="!configured(platform)" class="helper-text">Setup required</span>
          </article>
        </div>
        <h2>Connected resources</h2>
        <p v-if="!workspace.connections.length" class="helper-text">
          No accounts connected for this client. Open Setup to configure your developer apps.
        </p>
        <article v-for="c in workspace.connections" :key="c.name" class="connection-record">
          <header>
            <div>
              <span class="channel-tag">{{ c.platform }}</span>
              <h3>{{ c.label || c.platform }}</h3>
              <p>
                {{ c.status }}<span v-if="c.last_checked"> · checked {{ c.last_checked }} UTC</span>
              </p>
            </div>
            <div v-if="canManage" class="inline-actions">
              <button
                v-if="c.enabled && c.resource_id"
                class="button"
                :disabled="busy"
                @click="connectionAction(c, 'check')"
              >
                Check access</button
              ><button
                v-if="c.enabled && c.status === 'Select resource'"
                class="button"
                :disabled="busy"
                @click="connectionAction(c, 'discover')"
              >
                Find accounts</button
              ><button
                v-if="c.enabled"
                class="text-button"
                :disabled="busy"
                @click="connectionAction(c, 'disconnect')"
              >
                Disconnect
              </button>
            </div>
          </header>
          <p v-if="c.last_error" class="error-box">{{ c.last_error }}</p>
          <div v-if="c.resources.length && c.status === 'Select resource'" class="resource-choices">
            <button
              v-for="r in c.resources"
              :key="r.id + r.parent"
              class="button"
              :disabled="busy"
              @click="choose(c, r)"
            >
              {{ r.label }} · {{ r.id }}
            </button>
          </div>
        </article>
      </section>
      <section v-else-if="tab === 'Publishing'">
        <div class="ops-toolbar">
          <div>
            <h2>API deliveries</h2>
            <p class="helper-text">
              Posts must be Ready and belong to this client’s linked projects. Times are UTC.
            </p>
          </div>
          <button
            v-if="canManage"
            class="button primary"
            :disabled="
              busy ||
              !workspace.connections.some(
                (c) => c.status === 'Connected' && !['Website', 'WhatsApp'].includes(c.platform),
              )
            "
            @click="openDelivery"
          >
            Schedule API post
          </button>
        </div>
        <p v-if="!workspace.deliveries.length" class="helper-text">
          No API deliveries yet.
          <router-link to="/marketing">Prepare content in the social planner ↗</router-link>
        </p>
        <article v-for="d in workspace.deliveries" :key="d.name" class="connection-record">
          <header>
            <div>
              <strong>{{ posts.find((p) => p.name === d.post)?.title || d.post }}</strong>
              <p>
                {{ workspace.connections.find((c) => c.name === d.connection)?.label }} ·
                {{ d.run_at }} UTC
              </p>
              <span class="channel-tag">{{ d.state }}</span>
            </div>
            <button
              v-if="d.state === 'Queued' && canManage"
              class="button"
              :disabled="busy"
              @click="cancel(d.name)"
            >
              Cancel
            </button>
          </header>
          <p v-if="d.last_error" class="error-box">{{ d.last_error }}</p>
          <form
            v-if="canManage && ['Sending', 'Needs review'].includes(d.state)"
            class="inline-actions"
            @submit.prevent="
              run(async () => {
                await social.resolve(d.name, reconciledURL[d.name] || '')
                await loadWorkspace()
                notice = 'Delivery recorded as manually verified.'
              })
            "
          >
            <input
              v-model="reconciledURL[d.name]"
              type="url"
              required
              aria-label="Verified published post URL"
              placeholder="https://� published post URL"
            /><button class="button" :disabled="busy">Record verified live post</button>
          </form>
          <button
            v-if="d.state === 'Awaiting creator' && canManage"
            class="button"
            :disabled="busy"
            @click="
              run(async () => {
                await social.refreshDelivery(d.name)
                await loadWorkspace()
              })
            "
          >
            Check creator completion
          </button>
          <p v-if="d.remote_id" class="helper-text">Provider reference: {{ d.remote_id }}</p>
          <a v-if="d.remote_url" :href="d.remote_url" target="_blank" rel="noopener noreferrer"
            >View published post ↗</a
          >
        </article>
        <p class="helper-text">
          Needs review or Sending means a provider may have received the post. Check the provider
          before creating another delivery. Instagram currently supports single images; TikTok
          supports direct video URLs on a verified domain.
        </p>
      </section>
      <section v-else-if="tab === 'Inbox'">
        <h2>Shared inbox & reviews</h2>
        <p class="helper-text">
          Facebook, Instagram, and WhatsApp conversations arrive through signed webhooks. Google
          reviews can be imported below. Text replies are supported; WhatsApp also supports approved
          text-only templates.
        </p>
        <div class="inline-actions">
          <button
            v-for="c in workspace.connections.filter(
              (c) => c.platform === 'Google Business' && c.status === 'Connected',
            )"
            :key="c.name"
            class="button"
            :disabled="busy"
            @click="
              run(async () => {
                await social.reviews(c.name)
                await loadWorkspace()
                notice = 'Latest Google reviews imported.'
              })
            "
          >
            Import reviews � {{ c.label }}
          </button>
        </div>
        <div class="client-inbox">
          <aside>
            <p v-if="!workspace.threads.length">No conversations received for this client.</p>
            <button
              v-for="t in workspace.threads"
              :key="t.name"
              :disabled="busy"
              :class="{ active: activeThread?.name === t.name }"
              @click="openThread(t)"
            >
              <MessageSquare :size="16" /><span
                ><strong>{{ t.label || t.contact }}</strong
                ><small>{{ t.state }} · {{ t.assigned_to || 'Unassigned' }}</small></span
              >
            </button>
          </aside>
          <div v-if="activeThread" class="thread-detail">
            <div class="ops-toolbar">
              <h3>{{ activeThread.contact }}</h3>
              <div class="inline-actions">
                <select v-model="activeThread.assigned_to" aria-label="Assign conversation">
                  <option value="">Unassigned</option>
                  <option v-for="u in current.members" :key="u">{{ u }}</option></select
                ><select v-model="activeThread.state" aria-label="Conversation status">
                  <option>Open</option>
                  <option>Resolved</option></select
                ><button class="button" :disabled="busy" @click="updateThread">Save</button>
              </div>
            </div>
            <div class="message-history">
              <article
                v-for="m in messages"
                :key="m.name"
                :class="{ outbound: m.direction === 'Outbound' }"
              >
                <small>{{ m.direction }} · {{ m.sent_at }} UTC</small>
                <p>{{ m.body }}</p>
                <small>{{ m.delivery_status }}</small>
              </article>
            </div>
            <form @submit.prevent="sendReply">
              <label v-if="threadConnection?.platform === 'WhatsApp'"
                >Approved template (optional)<select v-model="templateName">
                  <option value="">Free text within the 24-hour reply window</option>
                  <option
                    v-for="t in approvedTemplates"
                    :key="t.name + t.language"
                    :value="t.name + ':' + t.language"
                  >
                    {{ t.name }} · {{ t.language }}
                  </option>
                </select></label
              >
              <p v-if="chosenTemplate" class="template-preview">
                {{
                  chosenTemplate.components
                    .filter((c) => c.text)
                    .map((c) => c.text)
                    .join('\n')
                }}
              </p>
              <label v-else
                >Reply<textarea v-model="replyBody" maxlength="4096" required rows="4" /></label
              ><button
                class="button primary"
                :disabled="busy || threadConnection?.status !== 'Connected'"
              >
                {{
                  busy
                    ? 'Working…'
                    : threadConnection?.platform === 'Google Business'
                      ? 'Publish review reply'
                      : 'Send reply'
                }}
              </button>
            </form>
          </div>
          <div v-else class="client-empty">Choose a conversation.</div>
        </div>
      </section>
      <section v-else-if="tab === 'Reports'">
        <h2>Connection reports</h2>
        <p class="helper-text">
          Check access on a connected account to fetch fresh provider data. Website reports cover
          the previous 28 days. No sample figures are shown.
        </p>
        <p v-if="!workspace.connections.some((c) => c.last_checked)" class="helper-text">
          No provider data fetched yet.
        </p>
        <article
          v-for="c in workspace.connections.filter((c) => c.last_checked)"
          :key="c.name"
          class="connection-record"
        >
          <h3>{{ c.platform }} · {{ c.label }}</h3>
          <p>{{ c.status }} · {{ c.last_checked }} UTC</p>
          <template v-if="c.platform === 'Website' && c.parent_id === 'GA4'"
            ><div
              v-for="(metric, i) in c.metrics.metricHeaders || []"
              :key="metric.name"
              class="metric-row"
            >
              <strong>{{ metric.name }}</strong><span>{{
                c.metrics.rows?.[0]?.metricValues?.[i]?.value || '0'
              }}</span>
            </div></template
          ><template v-else-if="c.platform === 'Website'"
            ><div
              v-for="key in ['clicks', 'impressions', 'ctr', 'position']"
              :key="key"
              class="metric-row"
            >
              <strong>{{ key }}</strong><span>{{ c.metrics.rows?.[0]?.[key] ?? 'No data' }}</span>
            </div></template
          >
          <p v-else class="helper-text">
            Account access and capability data retrieved. Full engagement reporting is not available
            in this version.
          </p>
          <details>
            <summary>Provider diagnostics</summary>
            <pre>{{ JSON.stringify(c.metrics, null, 2) }}</pre>
          </details>
        </article>
      </section>
      <section v-else class="setup-guide">
        <h2>Developer app setup</h2>
        <p>
          Configure each provider once on the installed site, then authorize and select resources
          for each client separately.
        </p>
        <a
          v-if="!isPreview && session.boot?.can_manage_settings"
          class="button"
          href="/app/esafe-social-provider"
          target="_blank"
          rel="noopener noreferrer"
          >Open provider settings ↗</a
        >
        <ol>
          <li>
            <strong>Meta:</strong> add the app ID, app secret, supported Graph API version, and
            webhook verification token in ESAFE Social Provider. Enable required Facebook
            Pages/Instagram permissions. For WhatsApp, use an authorized system-user token, WABA ID,
            and phone number ID. This version uses administrator credential onboarding for WhatsApp.
          </li>
          <li>
            <strong>TikTok:</strong> configure Login Kit and Content Posting API, register the
            callback, and verify the media domain. Public direct publishing depends on TikTok audit
            approval and creator eligibility.
          </li>
          <li>
            <strong>Google:</strong> enable Business Profile APIs, Analytics Admin/Data APIs, and
            Search Console API as needed. Configure the OAuth consent screen and Web application
            credentials. Business Profile requires API access approval.
          </li>
          <li>
            <strong>Media:</strong> add comma-separated public media hostnames to the provider’s
            Media Domains setting. Folder links cannot be published as images or videos.
          </li>
          <li>
            <strong>Workers:</strong> run Frappe migration, restart workers, and enable the
            scheduler and long queue. The publishing dispatcher runs every minute.
          </li>
        </ol>
        <label
          >OAuth callback<input
            :value="workspace.redirect_uri || 'Shown on the installed HTTPS site'"
            readonly /></label
        ><label
          >Meta webhook callback<input
            :value="workspace.webhook_uri || 'Shown on the installed HTTPS site'"
            readonly
        /></label>
        <p class="helper-text">
          Subscribe the Meta app to WhatsApp messages. Connection checks prove API access, not
          business ownership verification. Never put app secrets in posts or captions.
        </p>
      </section>
    </template>
    <dialog ref="editor" class="modal operation-modal" @cancel.prevent="!busy && editor?.close()">
      <form @submit.prevent="saveClient">
        <header class="dialog-heading">
          <h2>{{ editing ? 'Edit client' : 'New client workspace' }}</h2>
          <button type="button" class="button" :disabled="busy" @click="editor?.close()">
            Close
          </button>
        </header>
        <div v-if="error" class="error-box" role="alert">{{ error }}</div>
        <label>Client name<input v-model="draft.title" required maxlength="140" /></label
        ><label
          >Company<select v-model="draft.company" required :disabled="!!editing">
            <option v-for="c in session.boot?.companies" :key="c.name">{{ c.name }}</option>
          </select></label
        ><label
          >ERPNext Customer<select
            v-model="draft.customer"
            required
            :disabled="!!editing?.customer"
          >
            <option value="" disabled>Choose a customer</option>
            <option v-for="c in session.boot?.customers" :key="c.name" :value="c.name">
              {{ c.customer_name }}
            </option>
          </select></label
        ><label
          >Website URL<input
            v-model="draft.website"
            type="url"
            placeholder="https://client.example"
        /></label>
        <fieldset>
          <legend>Linked projects</legend>
          <p class="helper-text">API publishing can only use posts from these projects.</p>
          <label v-for="p in matchingProjects" :key="p.name" class="check-row"
            ><input v-model="draft.projects" type="checkbox" :value="p.name" />{{
              p.project_name
            }}</label
          >
          <p v-if="!matchingProjects.length" class="helper-text">
            No projects match the company and customer.
          </p>
        </fieldset>
        <fieldset>
          <legend>Internal team members</legend>
          <label v-for="u in session.boot?.users" :key="u.name" class="check-row"
            ><input
              v-model="draft.members"
              type="checkbox"
              :value="u.name"
              :disabled="u.name === session.boot?.user"
            />{{ u.full_name }}</label
          >
        </fieldset>
        <button class="button primary" :disabled="busy">Save client</button>
      </form>
    </dialog>
    <dialog
      ref="whatsappDialog"
      class="modal operation-modal"
      @close="wa.token = ''"
      @cancel.prevent="!busy && whatsappDialog?.close()"
    >
      <form @submit.prevent="saveWhatsApp">
        <header class="dialog-heading">
          <h2>Connect WhatsApp Cloud API</h2>
          <button type="button" class="button" :disabled="busy" @click="whatsappDialog?.close()">
            Close
          </button>
        </header>
        <div v-if="error" class="error-box">{{ error }}</div>
        <p>
          Use a business-authorized system-user token with WhatsApp messaging and management
          permissions. Credentials are encrypted on the server.
        </p>
        <label
          >WhatsApp Business Account ID<input
            v-model="wa.business"
            required
            autocomplete="off" /></label
        ><label>Phone number ID<input v-model="wa.phone" required autocomplete="off" /></label
        ><label
          >System-user access token<input
            v-model="wa.token"
            type="password"
            required
            autocomplete="off" /></label
        ><button class="button primary" :disabled="busy || isPreview">Check and connect</button>
      </form>
    </dialog>
    <dialog
      ref="deliveryDialog"
      class="modal operation-modal"
      @cancel.prevent="!busy && deliveryDialog?.close()"
    >
      <form @submit.prevent="schedule">
        <header class="dialog-heading">
          <h2>Schedule API publishing</h2>
          <button type="button" class="button" :disabled="busy" @click="deliveryDialog?.close()">
            Close
          </button>
        </header>
        <div v-if="error" class="error-box">{{ error }}</div>
        <label
          >Client channel<select v-model="delivery.connection" required>
            <option value="">Choose account</option>
            <option
              v-for="c in workspace?.connections.filter(
                (c) => c.status === 'Connected' && !['Website', 'WhatsApp'].includes(c.platform),
              )"
              :key="c.name"
              :value="c.name"
            >
              {{ c.platform }} · {{ c.label }}
            </option>
          </select></label
        ><label
          >Ready post<select v-model="delivery.post" required>
            <option value="">Choose reviewed content</option>
            <option v-for="p in availablePosts" :key="p.name" :value="p.name">{{ p.title }}</option>
          </select></label
        >
        <p v-if="!availablePosts.length" class="helper-text">
          No Ready posts match this client and channel. Add a project to the client and prepare its
          post in Social planner.
        </p>
        <label
          >Publish at (UTC)<input v-model="delivery.run_at" type="datetime-local" required
        /></label>
        <template v-if="activeConnection?.platform === 'TikTok'">
          <label
            >Upload mode<select v-model="delivery.mode">
              <option value="draft">Send draft to TikTok inbox</option>
              <option
                v-if="workspace?.providers.find((p) => p.provider === 'TikTok')?.direct_post"
                value="direct"
              >
                Direct post (approved apps)
              </option>
            </select></label
          >
          <p v-if="delivery.mode === 'draft'" class="helper-text">
            The creator must open the TikTok inbox notification to edit and publish the video. The
            caption is kept here for reference and is not transferred by the draft-upload API.
          </p>
          <template v-else
            ><button
              class="button"
              type="button"
              :disabled="busy"
              @click="connectionAction(activeConnection!, 'check')"
            >
              Refresh creator permissions</button
            ><label
              >Visibility<select v-model="delivery.privacy" required>
                <option value="">Choose visibility</option>
                <option v-for="p in privacyOptions" :key="p">{{ p }}</option>
              </select></label
            ></template
          >
          <label class="check-row"
            ><input v-model="delivery.consent" type="checkbox" required />{{
              delivery.mode === 'draft'
                ? 'I approve sending this video to the selected TikTok account for the creator to finish.'
                : 'I approve publishing this video with the selected visibility. Comments, Duet, and Stitch will be disabled.'
            }}</label
          >
        </template>
        <p class="helper-text">
          Scheduling sends the supported content to the selected account at the chosen time. Edits
          after scheduling stop delivery for review.
        </p>
        <button class="button primary" :disabled="busy">Queue API delivery</button>
      </form>
    </dialog>
  </div>
</template>
<style scoped>
.client-context {
  display: flex;
  flex-wrap: wrap;
  gap: 12px 22px;
  padding: 18px 0;
  font-size: 13px;
}
.client-context span {
  color: var(--muted);
}
.client-empty {
  display: grid;
  justify-items: center;
  gap: 12px;
  padding: 50px 20px;
  color: var(--muted);
  text-align: center;
}
.channel-connect-list {
  border: 1px solid var(--line);
  border-radius: 12px;
  margin-bottom: 28px;
  background: white;
}
.channel-connect-list article {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 14px;
  padding: 18px 22px;
  border-bottom: 1px solid var(--line);
}
.channel-connect-list article:last-child {
  border-bottom: 0;
}
.channel-connect-list article > div {
  flex: 1;
  min-width: 160px;
}
.channel-connect-list p,
.connection-record p {
  margin: 7px 0;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.6;
}
.connection-record {
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 20px;
  margin: 14px 0;
  background: white;
  overflow-wrap: anywhere;
}
.connection-record header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.connection-record h3 {
  margin: 10px 0;
}
.connection-record .error-box {
  color: #a0293a;
}
.resource-choices {
  display: grid;
  gap: 8px;
  margin-top: 18px;
}
.resource-choices button {
  white-space: normal;
  text-align: left;
  overflow-wrap: anywhere;
}
.client-inbox {
  display: grid;
  grid-template-columns: minmax(180px, 260px) minmax(0, 1fr);
  border: 1px solid var(--line);
  background: white;
  border-radius: 12px;
  overflow: hidden;
}
.client-inbox aside {
  border-right: 1px solid var(--line);
  padding: 12px;
}
.client-inbox aside button {
  width: 100%;
  display: flex;
  gap: 10px;
  padding: 14px 8px;
  background: white;
  border: 0;
  text-align: left;
  cursor: pointer;
  color: inherit;
}
.client-inbox aside button.active {
  background: #f1edff;
}
.client-inbox aside small {
  display: block;
  margin-top: 7px;
  font-size: 11px;
}
.thread-detail {
  padding: 20px;
  min-width: 0;
}
.thread-detail .ops-toolbar {
  flex-wrap: wrap;
}
.thread-detail select {
  max-width: 220px;
}
.thread-detail form,
.setup-guide {
  display: grid;
  gap: 16px;
}
.message-history {
  max-height: 440px;
  overflow: auto;
  display: grid;
  gap: 12px;
  margin: 20px 0;
}
.message-history article {
  padding: 14px;
  background: #f3f4f8;
  border-radius: 8px;
  margin-right: 28px;
}
.message-history article.outbound {
  background: #f0ebff;
  margin-left: 28px;
  margin-right: 0;
}
.message-history p,
.template-preview {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.message-history small {
  font-size: 11px;
  color: var(--muted);
}
.clients-page label {
  display: grid;
  gap: 7px;
  font-size: 13px;
}
.clients-page fieldset {
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 14px;
  margin: 16px 0;
}
.clients-page .check-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 6px 0;
}
.check-row input {
  width: 16px;
  flex-shrink: 0;
  margin-top: 3px;
}
.metric-row {
  display: flex;
  justify-content: space-between;
  padding: 12px 0;
  border-bottom: 1px solid var(--line);
  font-size: 14px;
}
.setup-guide {
  max-width: 850px;
}
.setup-guide li {
  margin-bottom: 18px;
  line-height: 1.7;
}
.connection-record pre {
  overflow: auto;
  max-height: 300px;
  font-size: 12px;
  padding: 12px;
  background: #f7f7fa;
}
.clients-page .tabs {
  flex-wrap: wrap;
}
@media (max-width: 700px) {
  .client-inbox {
    grid-template-columns: minmax(0, 1fr);
  }
  .client-inbox aside {
    border-right: 0;
    border-bottom: 1px solid var(--line);
    max-height: 220px;
    overflow: auto;
  }
  .clients-page .ops-toolbar,
  .clients-page .inline-actions {
    flex-wrap: wrap;
  }
  .clients-page select {
    max-width: 100%;
  }
}
</style>
