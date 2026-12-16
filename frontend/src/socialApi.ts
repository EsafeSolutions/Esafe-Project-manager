import { call, isPreview, readDB, session } from './api'
export const channels = [
  'Facebook',
  'Instagram',
  'WhatsApp',
  'TikTok',
  'Google Business',
  'Website',
] as const
export type Channel = (typeof channels)[number]
export interface SocialClient {
  name: string
  modified: string
  title: string
  company: string
  customer: string
  website: string
  members: string[]
  projects: string[]
  enabled: number
  can_manage: boolean
}
export interface Connection {
  name: string
  modified: string
  client: string
  provider: string
  platform: Channel
  label: string
  resource_id: string
  parent_id: string
  enabled: number
  status: string
  last_checked: string
  last_error: string
  resources: { id: string; label: string; parent?: string }[]
  metrics: Record<string, any>
}
export interface Delivery {
  name: string
  connection: string
  post: string
  run_at: string
  state: string
  remote_id: string
  remote_url: string
  last_error: string
}
export interface Thread {
  name: string
  connection: string
  contact: string
  label: string
  assigned_to: string
  state: string
  last_inbound: string
}
export interface Message {
  name: string
  direction: string
  body: string
  sent_at: string
  delivery_status: string
  requested_by: string
}
export interface Template {
  name: string
  status: string
  language: string
  components: { type: string; format?: string; text?: string }[]
}
export interface Workspace {
  connections: Connection[]
  deliveries: Delivery[]
  threads: Thread[]
  providers: {
    provider: string
    configured: boolean
    media_domains: string
    direct_post?: boolean
  }[]
  redirect_uri: string
  webhook_uri: string
  can_manage: boolean
  projects: string[]
}
const storage = 'esafe-social-clients-v1'
const remote = <T>(method: string, args: object = {}, mutation = false) =>
  call<T>(method, args, mutation, 'social')
function localClients(): SocialClient[] {
  return JSON.parse(localStorage.getItem(storage) || '[]')
}
function installed() {
  if (isPreview)
    throw Error(
      'Live integrations require the installed HTTPS Frappe site. Preview never contacts providers or stores credentials.',
    )
}
export const social = {
  async clients(): Promise<SocialClient[]> {
    return isPreview
      ? localClients().filter((c) => !session.company || c.company === session.company)
      : remote('clients', { company: session.company || undefined })
  },
  async saveClient(
    data: Omit<SocialClient, 'name' | 'modified' | 'can_manage'>,
    previous?: SocialClient,
  ): Promise<{ name: string }> {
    if (!isPreview)
      return remote(
        'save_client',
        { data, name: previous?.name, modified: previous?.modified },
        true,
      )
    if (!data.title.trim() || !data.company) throw Error('Enter a client name and company.')
    if (!data.customer || !session.boot?.customers.some((c) => c.name === data.customer))
      throw Error('Choose an ERPNext Customer for this client workspace.')
    if (previous?.customer && previous.customer !== data.customer)
      throw Error(
        'The linked Customer cannot be changed. Create a separate client workspace for another customer.',
      )
    const projects = readDB().projects
    if (
      data.projects.some(
        (name) =>
          !projects.some(
            (p) => p.name === name && p.company === data.company && p.customer === data.customer,
          ),
      )
    )
      throw Error('Every linked project must belong to the selected company and customer.')
    if (data.website) {
      const url = new URL(data.website)
      if (url.protocol !== 'https:' || url.username || url.password)
        throw Error('Use a public HTTPS website URL.')
    }
    const rows = localClients()
    if (previous && rows.find((c) => c.name === previous.name)?.modified !== previous.modified)
      throw Error('This client changed. Reload before saving.')
    const row = {
      ...data,
      name: previous?.name || crypto.randomUUID(),
      modified: new Date().toISOString(),
      can_manage: true,
    }
    if (!row.members.includes(session.boot!.user)) row.members.push(session.boot!.user)
    localStorage.setItem(storage, JSON.stringify([...rows.filter((c) => c.name !== row.name), row]))
    return { name: row.name }
  },
  async workspace(client: string): Promise<Workspace> {
    if (!isPreview) return remote('workspace', { client })
    return {
      connections: [],
      deliveries: [],
      threads: [],
      providers: ['Meta', 'TikTok', 'Google'].map((provider) => ({
        provider,
        configured: false,
        media_domains: '',
      })),
      redirect_uri: '',
      webhook_uri: '',
      can_manage: true,
      projects: localClients().find((c) => c.name === client)?.projects || [],
    }
  },
  async connect(client: string, platform: Channel): Promise<{ url: string }> {
    installed()
    return remote('connect', { client, platform }, true)
  },
  async whatsapp(
    client: string,
    phone_id: string,
    business_id: string,
    access_token: string,
  ): Promise<Connection> {
    installed()
    return remote('connect_whatsapp', { client, phone_id, business_id, access_token }, true)
  },
  async discover(connection: string): Promise<Connection> {
    installed()
    return remote('discover', { connection }, true)
  },
  async select(connection: string, resource_id: string, parent_id = ''): Promise<Connection> {
    installed()
    return remote('select_resource', { connection, resource_id, parent_id }, true)
  },
  async check(connection: string): Promise<Connection> {
    installed()
    return remote('check_connection', { connection }, true)
  },
  async disconnect(connection: string): Promise<Connection> {
    installed()
    return remote('disconnect', { connection }, true)
  },
  async schedule(
    connection: string,
    post: string,
    run_at: string,
    request_key: string,
    options: object,
  ): Promise<{ name: string }> {
    installed()
    return remote('schedule_post', { connection, post, run_at, request_key, options }, true)
  },
  async cancel(delivery: string) {
    installed()
    return remote('cancel_delivery', { delivery }, true)
  },
  async refreshDelivery(delivery: string) {
    installed()
    return remote('refresh_delivery', { delivery }, true)
  },
  async resolve(delivery: string, published_url: string) {
    installed()
    return remote('resolve_delivery', { delivery, published_url }, true)
  },
  async messages(thread: string): Promise<Message[]> {
    installed()
    return remote('thread_messages', { thread })
  },
  async assign(thread: string, assigned_to: string, state: string) {
    installed()
    return remote('update_thread', { thread, assigned_to, state }, true)
  },
  async templates(connection: string): Promise<Template[]> {
    installed()
    return remote('templates', { connection })
  },
  async reviews(connection: string) {
    installed()
    return remote('sync_reviews', { connection }, true)
  },
  async reply(
    thread: string,
    body: string,
    request_key: string,
    template?: { name: string; language: string },
  ): Promise<{ name: string; delivery_status: string }> {
    installed()
    return remote('reply', { thread, body, request_key, template }, true)
  },
}
