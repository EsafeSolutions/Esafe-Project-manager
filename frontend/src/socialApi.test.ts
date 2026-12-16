import { beforeEach, describe, expect, it, vi } from 'vitest'
const state = vi.hoisted(() => ({ preview: true, call: vi.fn(), company: '' }))
vi.mock('./api', () => ({
  get isPreview() {
    return state.preview
  },
  call: state.call,
  readDB: () => ({
    projects: [{ name: 'PROJECT-A', company: 'Company A', customer: 'CUSTOMER-A' }],
  }),
  session: {
    get company() {
      return state.company
    },
    boot: {
      user: 'manager@example.test',
      customers: [{ name: 'CUSTOMER-A' }, { name: 'CUSTOMER-B' }],
    },
  },
}))
import { social } from './socialApi'
const store = new Map<string, string>()
beforeEach(() => {
  state.preview = true
  state.company = ''
  state.call.mockReset()
  store.clear()
  vi.stubGlobal('localStorage', {
    getItem: (key: string) => store.get(key) || null,
    setItem: (key: string, value: string) => store.set(key, value),
  })
})
const input = {
  title: 'Client A',
  company: 'Company A',
  customer: 'CUSTOMER-A',
  website: 'https://client.example',
  members: [] as string[],
  projects: ['PROJECT-A'],
  enabled: 1,
}
describe('client workspace preview', () => {
  it('persists separate client workspaces and scopes the company list', async () => {
    await social.saveClient({ ...input })
    await social.saveClient({
      ...input,
      title: 'Client B',
      company: 'Company B',
      projects: [],
      members: [],
    })
    expect(await social.clients()).toHaveLength(2)
    state.company = 'Company B'
    const rows = await social.clients()
    expect(rows.map((r) => r.title)).toEqual(['Client B'])
    expect(rows[0]!.members).toContain('manager@example.test')
  })
  it('never stores provider credentials or simulates authorization in preview', async () => {
    await expect(social.whatsapp('CLIENT', 'PHONE', 'BUSINESS', 'secret-token')).rejects.toThrow(
      'installed HTTPS',
    )
    await expect(social.connect('CLIENT', 'TikTok')).rejects.toThrow('installed HTTPS')
    expect(store.size).toBe(0)
    expect(state.call).not.toHaveBeenCalled()
  })
  it('does not invent metrics, conversations, or connected accounts', async () => {
    const result = await social.workspace('CLIENT')
    expect(result.connections).toEqual([])
    expect(result.threads).toEqual([])
    expect(result.providers.every((p) => !p.configured)).toBe(true)
  })
  it('requires a secure website URL and a client name', async () => {
    await expect(social.saveClient({ ...input, website: 'http://client.example' })).rejects.toThrow(
      'HTTPS',
    )
    await expect(social.saveClient({ ...input, title: '' })).rejects.toThrow('client name')
  })
  it('requires a real Customer and rejects projects belonging to another Customer', async () => {
    await expect(social.saveClient({ ...input, customer: '' })).rejects.toThrow('ERPNext Customer')
    await expect(social.saveClient({ ...input, customer: 'UNKNOWN' })).rejects.toThrow(
      'ERPNext Customer',
    )
    await expect(social.saveClient({ ...input, customer: 'CUSTOMER-B' })).rejects.toThrow(
      'selected company and customer',
    )
    expect(store.size).toBe(0)
  })
  it('retains the Customer link and prevents moving an existing workspace to another Customer', async () => {
    await social.saveClient({ ...input })
    const previous = (await social.clients())[0]!
    expect(previous.customer).toBe('CUSTOMER-A')
    await expect(
      social.saveClient({ ...input, customer: 'CUSTOMER-B', projects: [] }, previous),
    ).rejects.toThrow('cannot be changed')
  })
})
describe('installed integration transport', () => {
  it('uses authenticated POST mutations and does not supply an acting user', async () => {
    state.preview = false
    state.call.mockResolvedValue({ url: 'https://provider.example' })
    await social.connect('CLIENT-A', 'Instagram')
    expect(state.call).toHaveBeenCalledWith(
      'connect',
      { client: 'CLIENT-A', platform: 'Instagram' },
      true,
      'social',
    )
    await social.schedule('CONN', 'POST', '2027-01-01T10:00', 'request-one', {})
    expect(state.call).toHaveBeenLastCalledWith(
      'schedule_post',
      {
        connection: 'CONN',
        post: 'POST',
        run_at: '2027-01-01T10:00',
        request_key: 'request-one',
        options: {},
      },
      true,
      'social',
    )
  })
})
