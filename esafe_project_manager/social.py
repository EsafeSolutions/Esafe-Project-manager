"""Client-scoped integration APIs. Internal DocTypes intentionally have no REST permissions."""
import base64
import hashlib
import json
import secrets
from datetime import datetime, timezone
import re

import frappe
from frappe.utils import get_url
from esafe_project_manager.api import require_access, _company, _read, _payload
from esafe_project_manager.social_rules import PLATFORMS, public_url, identifier, utc_datetime, reply_window, thread_key, webhook_signature, validate_post
from esafe_project_manager import social_providers as providers

CLIENT = 'ESAFE Social Client'
CONNECTION = 'ESAFE Social Connection'
DELIVERY = 'ESAFE Social Delivery'
THREAD = 'ESAFE Social Thread'
MESSAGE = 'ESAFE Social Message'


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def dumps(value):
    return json.dumps(value, ensure_ascii=False, default=str)


def array(value):
    parsed = frappe.parse_json(value) if isinstance(value, str) else value
    if not isinstance(parsed, list) or len(parsed) > 100 or any(not isinstance(v, str) for v in parsed):
        frappe.throw('Use a list of up to 100 names.')
    return list(dict.fromkeys(parsed))


def manager():
    return bool(set(frappe.get_roles()) & {'System Manager', 'Projects Manager'})


def _client(name, write=False, allow_disabled=False):
    require_access()
    doc = frappe.get_doc(CLIENT, name)
    _company(doc.company)
    if 'System Manager' not in frappe.get_roles() and frappe.session.user not in array(doc.members or '[]'):
        frappe.throw('You do not have access to this client.', frappe.PermissionError)
    if write and not manager():
        frappe.throw('A Projects Manager role is required for this action.', frappe.PermissionError)
    if not doc.enabled and not allow_disabled:
        frappe.throw('This client is archived.')
    if write and not allow_disabled and not doc.customer:
        frappe.throw('Edit this client and link an ERPNext Customer before managing its channels.')
    return doc


def _connection(name, write=False):
    doc = frappe.get_doc(CONNECTION, name)
    client = _client(doc.client, write)
    if not client.customer:
        frappe.throw('Edit this client and link an ERPNext Customer before using its channels.')
    return doc


def _safe(doc, fields):
    return {key: doc.get(key) for key in ['name', 'modified'] + fields.split()}


def connection_data(doc):
    row = _safe(doc, 'client provider platform label resource_id parent_id enabled status last_checked last_error')
    row['resources'] = frappe.parse_json(doc.resources or '[]')
    row['metrics'] = frappe.parse_json(doc.metrics or '{}')
    return row


def _check_revision(doc, modified):
    if str(doc.modified) != str(modified):
        frappe.throw('This record changed. Reload before saving.')


@frappe.whitelist()
def clients(company=None):
    require_access()
    filters = {'company': _company(company)} if company else {}
    rows = []
    for row in frappe.get_all(CLIENT, filters=filters, pluck='name', order_by='title', limit_page_length=500):
        try:
            doc = _client(row, allow_disabled=True)
        except frappe.PermissionError:
            continue
        item = _safe(doc, 'title company customer website enabled members projects')
        item['members'], item['projects'] = array(doc.members or '[]'), array(doc.projects or '[]')
        item['can_manage'] = manager()
        rows.append(item)
    return rows


@frappe.whitelist(methods=['POST'])
def save_client(data, name=None, modified=None):
    require_access()
    if not manager():
        frappe.throw('A Projects Manager role is required.', frappe.PermissionError)
    data = _payload(data)
    doc = _client(name, True, True) if name else frappe.new_doc(CLIENT)
    if name: _check_revision(doc, modified)
    company = _company(data.get('company'))
    if name and company != doc.company:
        frappe.throw('The client company cannot be changed.')
    title = str(data.get('title') or '').strip()
    if not title or len(title) > 140:
        frappe.throw('Enter a client name up to 140 characters.')
    customer = data.get('customer') or ''
    if not isinstance(customer, str) or not customer.strip():
        frappe.throw('Choose an ERPNext Customer for this client workspace.')
    if name and doc.customer and doc.customer != customer:
        frappe.throw('The linked Customer cannot be changed. Create a separate client workspace for another customer.')
    _read('Customer', customer)
    projects = array(data.get('projects') or [])
    for project in projects:
        project_doc = _read('Project', project)
        project_doc.check_permission('write')
        if project_doc.company != company:
            frappe.throw('Every linked project must belong to the client company.')
        if project_doc.customer != customer:
            frappe.throw('Every linked project must belong to the selected customer.')
    members = array(data.get('members') or [])
    if frappe.session.user not in members: members.append(frappe.session.user)
    for user in members:
        if not frappe.db.exists('User', {'name': user, 'enabled': 1, 'user_type': 'System User'}):
            frappe.throw('Choose enabled internal users.')
    website = str(data.get('website') or '').strip()
    if website: public_url(website)
    if name and set(array(doc.projects or '[]')) - set(projects):
        if frappe.db.exists(DELIVERY, {'client': name, 'state': ['in', ['Queued', 'Sending', 'Processing']]}):
            frappe.throw('Cancel or finish active deliveries before removing projects.')
    if data.get('enabled', 1) not in (0, 1, True, False):
        frappe.throw('Invalid enabled value.')
    if name and not data.get('enabled', 1) and frappe.db.exists(DELIVERY, {'client': name, 'state': ['in', ['Queued', 'Sending', 'Processing']]}):
        frappe.throw('Cancel or finish active deliveries before archiving this client.')
    doc.update(dict(title=title, company=company, customer=customer, website=website,
                    members=dumps(members), projects=dumps(projects), enabled=int(bool(data.get('enabled', 1)))))
    doc.save(ignore_permissions=True)
    return {'name': doc.name}


@frappe.whitelist()
def workspace(client):
    doc = _client(client)
    connections = [connection_data(frappe.get_doc(CONNECTION, name)) for name in
                   frappe.get_all(CONNECTION, filters={'client': client}, pluck='name', limit_page_length=500)]
    deliveries = frappe.get_all(DELIVERY, filters={'client': client},
        fields=['name', 'connection', 'post', 'run_at', 'state', 'remote_id', 'remote_url', 'last_error'],
        order_by='creation desc', limit_page_length=100)
    threads = frappe.get_all(THREAD, filters={'client': client},
        fields=['name', 'connection', 'contact', 'label', 'assigned_to', 'state', 'last_inbound'],
        order_by='modified desc', limit_page_length=100)
    configured = []
    for provider in ['Meta', 'TikTok', 'Google']:
        try:
            config = providers.settings(provider)
            configured.append({'provider': provider, 'configured': True,
                               'media_domains': config.media_domains or '',
                               'direct_post': bool(config.get('tiktok_direct_post')) if provider == 'TikTok' else True})
        except providers.ProviderError:
            configured.append({'provider': provider, 'configured': False, 'media_domains': ''})
    return {'connections': connections, 'deliveries': deliveries, 'threads': threads,
            'providers': configured, 'redirect_uri': redirect_uri(),
            'webhook_uri': get_url() + '/api/method/esafe_project_manager.social.meta_webhook',
            'can_manage': manager(), 'projects': array(doc.projects or '[]')}


def redirect_uri():
    return get_url() + '/api/method/esafe_project_manager.social.oauth_callback'


@frappe.whitelist(methods=['POST'])
def connect(client, platform):
    _client(client, True)
    if platform not in PLATFORMS or platform == 'WhatsApp':
        frappe.throw('Use the WhatsApp Cloud API credential form for this channel.')
    if not get_url().startswith('https://'):
        frappe.throw('Configure an HTTPS site URL before authorizing providers.')
    provider = PLATFORMS[platform]
    config = providers.settings(provider)
    state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    key = 'esafe:social:oauth:' + hashlib.sha256(state.encode()).hexdigest()
    frappe.cache.set_value(key, {'user': frappe.session.user, 'sid': frappe.session.sid,
        'client': client, 'platform': platform, 'verifier': verifier}, expires_in_sec=600)
    return {'url': providers.oauth_url(provider, platform, config, redirect_uri(), state, challenge)}


@frappe.whitelist()
def oauth_callback(state=None, code=None, error=None):
    require_access()
    if not isinstance(state, str) or not 20 <= len(state) <= 200:
        frappe.throw('Invalid authorization. Start again from Clients & channels.')
    key = 'esafe:social:oauth:' + hashlib.sha256(state.encode()).hexdigest()
    with frappe.cache.lock(key + ':lock', timeout=10):
        saved = frappe.cache.get_value(key)
        if not saved or saved['user'] != frappe.session.user or saved['sid'] != frappe.session.sid:
            frappe.throw('Authorization expired or belongs to another session. Start again.')
        frappe.cache.delete_value(key)
    _client(saved['client'], True)
    destination = '/esafe#/social-clients?client=' + saved['client']
    if error or not code:
        frappe.local.response.update(type='redirect', location=destination + '&oauth=cancelled')
        return
    platform = saved['platform']
    provider = PLATFORMS[platform]
    try:
        token = providers.exchange(provider, providers.settings(provider), code, redirect_uri(), saved['verifier'])
        doc = frappe.new_doc(CONNECTION)
        doc.update(dict(client=saved['client'], provider=provider, platform=platform, enabled=1,
                        status='Select resource', label=platform + ' authorization'))
        providers.save_token(doc, token)
        doc.save(ignore_permissions=True)
        # Commit credentials only after the session-bound authorization completes.
        frappe.db.commit()
    except providers.ProviderError as exc:
        frappe.throw(str(exc))
    frappe.local.response.update(type='redirect', location=destination + '&oauth=authorized')


@frappe.whitelist(methods=['POST'])
def discover(connection):
    doc = _connection(connection, True)
    with frappe.cache.lock('esafe:social:connection:' + doc.name, timeout=90):
        doc.reload()
        try:
            resources = providers.discover(doc, providers.access_token(doc))
            doc.resources = dumps([{k: v for k, v in row.items() if not k.startswith('_')} for row in resources])
            doc.last_error = ''
            doc.save(ignore_permissions=True)
        except providers.ProviderError as exc:
            doc.last_error = str(exc)
            doc.save(ignore_permissions=True)
    return connection_data(doc)


@frappe.whitelist(methods=['POST'])
def select_resource(connection, resource_id, parent_id=''):
    doc = _connection(connection, True)
    if doc.status != 'Select resource':
        frappe.throw('Create a new authorization to choose a different account or location.')
    with frappe.cache.lock('esafe:social:connection:' + doc.name, timeout=90):
        resources = providers.discover(doc, providers.access_token(doc))
        selected = next((r for r in resources if r['id'] == resource_id and (r.get('parent') or '') == parent_id), None)
        if not selected:
            frappe.throw('The selected resource is not available to this authorization.')
        # Serialize global resource binding to prevent cross-client routing mistakes.
        with frappe.cache.lock('esafe:social:resource:' + thread_key(doc.platform, resource_id), timeout=30):
            if frappe.db.exists(CONNECTION, {'platform': doc.platform, 'resource_id': resource_id,
                                            'enabled': 1, 'name': ['!=', doc.name]}):
                frappe.throw('This resource is already connected. Disconnect its existing binding before moving it.')
            doc.resource_id, doc.parent_id, doc.label = resource_id, parent_id, selected['label']
            if selected.get('_token'):
                doc.access_token = selected['_token']
            if doc.platform in ('Facebook', 'Instagram'):
                if not selected.get('_token'):
                    frappe.throw('Meta did not grant a Page token. Reauthorize with the required Page permissions.')
                providers.subscribe(doc, selected['_token'])
            doc.status, doc.resources, doc.last_error = 'Connected', '[]', ''
            doc.save(ignore_permissions=True)
            frappe.db.commit()
    return connection_data(doc)


@frappe.whitelist(methods=['POST'])
def connect_whatsapp(client, phone_id, business_id, access_token):
    _client(client, True)
    identifier(phone_id); identifier(business_id)
    if not isinstance(access_token, str) or not 20 <= len(access_token) <= 4096:
        frappe.throw('Enter a valid system-user access token generated in Meta Business settings.')
    providers.settings('Meta')
    with frappe.cache.lock('esafe:social:resource:' + thread_key('WhatsApp', phone_id), timeout=120):
        if frappe.db.exists(CONNECTION, {'platform': 'WhatsApp', 'resource_id': phone_id, 'enabled': 1}):
            frappe.throw('This WhatsApp number is already connected.')
        doc = frappe.new_doc(CONNECTION)
        doc.update(dict(client=client, platform='WhatsApp', provider='Meta', resource_id=phone_id,
                        parent_id=business_id, enabled=1, status='Connected', access_token=access_token))
        rows = providers.discover(doc, access_token)
        # Prove this number belongs to the selected WABA, not just that the token can read it.
        numbers = providers.request('GET', providers.graph(providers.settings('Meta')) + business_id + '/phone_numbers', access_token,
                                    params={'fields': 'id', 'limit': 100}).get('data', [])
        if phone_id not in [r['id'] for r in numbers]:
            frappe.throw('This phone number is not in the selected WhatsApp Business Account.')
        doc.label, doc.last_checked = rows[0]['label'], now()
        doc.save(ignore_permissions=True)
        providers.request('POST', providers.graph(providers.settings('Meta')) + business_id + '/subscribed_apps', access_token, data={})
        frappe.db.commit()
    return connection_data(doc)


@frappe.whitelist(methods=['POST'])
def check_connection(connection):
    doc = _connection(connection, True)
    if not doc.resource_id:
        frappe.throw('Discover and select an account first.')
    with frappe.cache.lock('esafe:social:connection:' + doc.name, timeout=90):
        doc.reload()
        try:
            metrics = providers.check(doc, providers.access_token(doc))
            doc.metrics, doc.status, doc.last_error = dumps(metrics), 'Connected', ''
        except providers.ProviderError as exc:
            doc.status, doc.last_error = 'Error', str(exc)
        doc.last_checked = now()
        doc.save(ignore_permissions=True)
    return connection_data(doc)


@frappe.whitelist(methods=['POST'])
def disconnect(connection):
    doc = _connection(connection, True)
    with frappe.cache.lock('esafe:social:connection:' + doc.name, timeout=90):
        doc.reload()
        if frappe.db.exists(DELIVERY, {'connection': doc.name, 'state': ['in', ['Sending', 'Processing']]}):
            frappe.throw('Finish or review in-flight publishing before disconnecting.')
        doc.enabled, doc.status = 0, 'Disconnected'
        doc.access_token = doc.refresh_token = ''
        doc.resources, doc.metrics = '[]', '{}'
        doc.save(ignore_permissions=True)
        # Password rows must be removed too: assigning an empty Password is not sufficient in Frappe.
        from frappe.utils.password import remove_encrypted_password
        for field in ('access_token', 'refresh_token'):
            remove_encrypted_password(CONNECTION, doc.name, field)
        frappe.db.set_value(DELIVERY, {'connection': doc.name, 'state': 'Queued'}, 'state', 'Cancelled')
    return connection_data(doc)


@frappe.whitelist(methods=['POST'])
def schedule_post(connection, post, run_at, request_key, options=None):
    doc = _connection(connection, True)
    client = _client(doc.client, True)
    record = _read('ESAFE Social Post', post)
    record.check_permission('write')
    if record.project not in array(client.projects or '[]') or record.company != client.company:
        frappe.throw('Link this post project to the selected client first.')
    if doc.status != 'Connected' or not doc.enabled or record.platform != doc.platform:
        frappe.throw('Choose a connected channel matching the post platform.')
    if record.status not in ('Ready', 'Scheduled'):
        frappe.throw('Review the post and mark it Ready before API publishing.')
    when = utc_datetime(run_at)
    if when < datetime.now(timezone.utc):
        frappe.throw('Choose a future UTC publishing time.')
    identifier(request_key)
    options = _payload(options or {})
    payload = validate_post(doc.platform, record.as_dict(), providers.settings(doc.provider).media_domains or '', options)
    if doc.platform == 'TikTok' and options.get('mode') != 'draft':
        if not providers.settings('TikTok').get('tiktok_direct_post'):
            frappe.throw('TikTok Direct Post is disabled. Choose draft upload and complete the post in TikTok.')
        creator = providers.check(doc, providers.access_token(doc)).get('data') or {}
        if options['privacy_level'] not in creator.get('privacy_level_options', []):
            frappe.throw('Refresh TikTok creator details and choose an available visibility.')
    key = thread_key(doc.client, request_key)
    with frappe.cache.lock('esafe:social:post:' + post, timeout=30):
        existing = frappe.db.get_value(DELIVERY, {'request_key': key}, ['name', 'connection', 'post'], as_dict=True)
        if existing:
            if existing.connection != connection or existing.post != post:
                frappe.throw('This request key was already used for a different delivery.')
            return {'name': existing.name}
        if frappe.db.exists(DELIVERY, {'post': post, 'connection': connection, 'state': ['in', ['Queued', 'Sending', 'Processing', 'Awaiting creator', 'Published', 'Needs review']]}):
            frappe.throw('This post already has an active, published, or uncertain delivery for this connection.')
        delivery = frappe.new_doc(DELIVERY)
        delivery.update(dict(client=client.name, connection=connection, post=post, requested_by=frappe.session.user,
                             request_key=key, run_at=when.replace(tzinfo=None), state='Queued', payload=dumps(payload)))
        delivery.save(ignore_permissions=True)
        frappe.db.commit()
    return {'name': delivery.name}


@frappe.whitelist(methods=['POST'])
def cancel_delivery(delivery):
    doc = frappe.get_doc(DELIVERY, delivery)
    _client(doc.client, True)
    with frappe.cache.lock('esafe:social:connection:' + doc.connection, timeout=90):
        doc.reload()
        if doc.state != 'Queued':
            frappe.throw('Only a queued delivery can be cancelled.')
        doc.state = 'Cancelled'
        doc.save(ignore_permissions=True)
    return {'state': doc.state}


@frappe.whitelist(methods=['POST'])
def resolve_delivery(delivery, published_url):
    doc = frappe.get_doc(DELIVERY, delivery)
    _client(doc.client, True)
    public_url(published_url)
    with frappe.cache.lock('esafe:social:connection:' + doc.connection, timeout=120):
        doc.reload()
        if doc.state not in ('Sending', 'Needs review'):
            frappe.throw('Only uncertain deliveries can be reconciled manually.')
        doc.state, doc.remote_url = 'Published', published_url
        doc.last_error = 'Manually verified by ' + frappe.session.user
        doc.save(ignore_permissions=True)
    return {'state': doc.state}


@frappe.whitelist(methods=['POST'])
def refresh_delivery(delivery):
    doc = frappe.get_doc(DELIVERY, delivery)
    _client(doc.client, True)
    conn = _connection(doc.connection, True)
    with frappe.cache.lock('esafe:social:connection:' + conn.name, timeout=90):
        doc.reload()
        if doc.state != 'Awaiting creator' or conn.platform != 'TikTok':
            frappe.throw('Only TikTok drafts awaiting the creator can be refreshed here.')
        doc.state = 'Processing'
        doc.save(ignore_permissions=True)
        frappe.enqueue('esafe_project_manager.social.deliver', delivery=doc.name, queue='long',
                       job_id='esafe-social-' + doc.name, deduplicate=True, enqueue_after_commit=True)
    return {'state': doc.state}


def schedule_due():
    for name in frappe.get_all(DELIVERY, filters={'state': ['in', ['Queued', 'Processing']], 'run_at': ['<=', now()]},
                               pluck='name', order_by='run_at', limit_page_length=100):
        frappe.enqueue('esafe_project_manager.social.deliver', delivery=name, queue='long',
                       job_id='esafe-social-' + name, deduplicate=True, enqueue_after_commit=True)


def deliver(delivery):
    job = frappe.get_doc(DELIVERY, delivery)
    if job.state not in ('Queued', 'Processing'):
        return
    original_user = frappe.session.user
    try:
        frappe.set_user(job.requested_by)
        if not frappe.db.get_value('User', job.requested_by, 'enabled'):
            raise providers.ProviderError('Requesting user is disabled.')
        client = _client(job.client, True)
        conn = _connection(job.connection, True)
        post = _read('ESAFE Social Post', job.post)
        post.check_permission('write')
        if post.project not in array(client.projects or '[]') or post.platform != conn.platform:
            raise providers.ProviderError('Client or channel access changed. Cancel and review the delivery.')
        with frappe.cache.lock('esafe:social:connection:' + conn.name, timeout=120):
            job.reload(); conn.reload()
            if job.state not in ('Queued', 'Processing') or utc_datetime(job.run_at) > datetime.now(timezone.utc):
                return
            if conn.status != 'Connected' or not conn.enabled:
                raise providers.ProviderError('Connection is unavailable. Reconnect and create a new delivery.')
            token = providers.access_token(conn)
            payload = frappe.parse_json(job.payload)
            current = validate_post(conn.platform, post.as_dict(), providers.settings(conn.provider).media_domains or '', payload.get('options'))
            if current != payload or post.status not in ('Ready', 'Scheduled'):
                raise providers.ProviderError('Post content or workflow changed after scheduling. Review and schedule again.')
            polling = job.state == 'Processing'
            job.state = 'Sending'
            job.attempts = (job.attempts or 0) + 1
            job.save(ignore_permissions=True)
            # Persist the boundary before remote writes. Crashes remain Sending; never blindly retry.
            frappe.db.commit()
            try:
                result = providers.poll(conn, job.remote_id, token) if polling else providers.publish(conn, payload, token)
            except providers.ProviderError as exc:
                job.state, job.last_error = 'Needs review', str(exc)
            else:
                job.state, job.remote_id = result['state'], result['id']
                job.remote_url, job.last_error = result.get('url') or '', ''
            job.save(ignore_permissions=True)
            frappe.db.commit()
    except (frappe.PermissionError, frappe.DoesNotExistError, providers.ProviderError, ValueError):
        frappe.db.rollback()
        # Authorization failures are recorded without leaking source document content.
        job.reload()
        if job.state not in ('Queued', 'Processing', 'Sending'):
            return
        state = 'Needs review' if job.remote_id or job.state in ('Sending', 'Processing') else 'Failed'
        frappe.db.set_value(DELIVERY, delivery, {'state': state, 'last_error': 'Access, content, or connection changed. Review this delivery.'})
        frappe.db.commit()
    finally:
        frappe.set_user(original_user)


@frappe.whitelist()
def thread_messages(thread):
    doc = frappe.get_doc(THREAD, thread)
    _client(doc.client)
    return frappe.get_all(MESSAGE, filters={'thread': thread, 'client': doc.client},
        fields=['name', 'direction', 'body', 'sent_at', 'delivery_status', 'requested_by'], order_by='creation asc', limit_page_length=200)


@frappe.whitelist(methods=['POST'])
def update_thread(thread, assigned_to='', state='Open'):
    doc = frappe.get_doc(THREAD, thread)
    client = _client(doc.client)
    if state not in ('Open', 'Resolved'):
        frappe.throw('Invalid conversation state.')
    if assigned_to and assigned_to not in array(client.members or '[]'):
        frappe.throw('Assign the conversation to a member of this client workspace.')
    doc.assigned_to, doc.state = assigned_to, state
    doc.save(ignore_permissions=True)
    return {'name': doc.name}


@frappe.whitelist()
def templates(connection):
    doc = _connection(connection)
    if doc.platform != 'WhatsApp':
        frappe.throw('Choose a WhatsApp connection.')
    return [r for r in providers.whatsapp_templates(doc, providers.access_token(doc)) if r.get('status') == 'APPROVED']


@frappe.whitelist(methods=['POST'])
def sync_reviews(connection):
    doc = _connection(connection)
    if doc.platform != 'Google Business' or doc.status != 'Connected':
        frappe.throw('Choose a connected Google Business location.')
    with frappe.cache.lock('esafe:social:connection:' + doc.name, timeout=90):
        for review in providers.reviews(doc, providers.access_token(doc)):
            review_id = review.get('reviewId')
            if not review_id: continue
            identifier(review_id)
            identity = thread_key(doc.name, review_id)
            name = frappe.db.get_value(THREAD, {'identity': identity}, 'name')
            thread = frappe.get_doc(THREAD, name) if name else frappe.new_doc(THREAD)
            thread.update(dict(client=doc.client, connection=doc.name, contact=review_id, identity=identity,
                label=(review.get('reviewer') or {}).get('displayName') or 'Google reviewer'))
            thread.state = thread.state or 'Open'
            thread.save(ignore_permissions=True)
            # A review update replaces its imported text instead of creating duplicate messages.
            remote_id = 'review-' + identity
            message_name = frappe.db.get_value(MESSAGE, {'remote_id': remote_id}, 'name')
            message = frappe.get_doc(MESSAGE, message_name) if message_name else frappe.new_doc(MESSAGE)
            message.update(dict(client=doc.client, thread=thread.name, remote_id=remote_id, direction='Inbound',
                body=str(review.get('starRating') or '') + '\n' + str(review.get('comment') or ''),
                sent_at=utc_datetime(review.get('updateTime') or now()).replace(tzinfo=None), delivery_status='Imported'))
            message.save(ignore_permissions=True)
        doc.last_checked = now()
        doc.save(ignore_permissions=True)
    return {'synced': True}


@frappe.whitelist(methods=['POST'])
def reply(thread, body, request_key, template=None):
    doc = frappe.get_doc(THREAD, thread)
    _client(doc.client)
    with frappe.cache.lock('esafe:social:connection:' + doc.connection, timeout=120):
        return _reply(thread, body, request_key, template)


def _reply(thread, body, request_key, template=None):
    doc = frappe.get_doc(THREAD, thread)
    _client(doc.client)
    conn = _connection(doc.connection)
    if conn.platform not in ('WhatsApp', 'Facebook', 'Instagram', 'Google Business') or conn.status != 'Connected':
        frappe.throw('Choose a connected supported conversation.')
    identifier(request_key)
    if not isinstance(body, str) or not 1 <= len(body.strip()) <= 4096:
        frappe.throw('Enter a message up to 4096 characters.')
    if conn.platform == 'Instagram' and len(body.encode('utf-8')) > 1000:
        frappe.throw('Instagram replies must be 1000 UTF-8 bytes or fewer.')
    if conn.platform == 'Facebook' and len(body) > 2000:
        frappe.throw('Facebook replies must be 2000 characters or fewer.')
    chosen = None
    if template and conn.platform != 'WhatsApp':
        frappe.throw('Templates are only supported for WhatsApp.')
    if template:
        template = _payload(template)
        approved = providers.whatsapp_templates(conn, providers.access_token(conn))
        chosen = next((t for t in approved if t.get('status') == 'APPROVED' and t['name'] == template.get('name') and t['language'] == template.get('language')), None)
        if not chosen or any(c.get('format') not in (None, 'TEXT') or '{{' in c.get('text', '') or c.get('type') == 'BUTTONS' for c in chosen.get('components', [])):
            frappe.throw('Choose an approved text-only template without variables or buttons.')
        chosen = {'name': chosen['name'], 'language': {'code': chosen['language']}}
    elif conn.platform != 'Google Business' and not reply_window(doc.last_inbound):
        frappe.throw('The 24-hour reply window is closed. For WhatsApp, choose an approved template.')
    key = thread_key(doc.name, request_key)
    with frappe.cache.lock('esafe:social:reply:' + key, timeout=90):
        existing = frappe.db.get_value(MESSAGE, {'request_key': key}, ['name', 'delivery_status', 'body'], as_dict=True)
        if existing and existing.body != body:
            frappe.throw('This request key was used for a different message. Reload the conversation.')
        if existing: return existing
        message = frappe.new_doc(MESSAGE)
        message.update(dict(client=doc.client, thread=doc.name, direction='Outbound', body=body,
                            sent_at=now(), delivery_status='Sending', request_key=key, requested_by=frappe.session.user))
        message.save(ignore_permissions=True)
        frappe.db.commit()
        try:
            token = providers.access_token(conn)
            if conn.platform == 'WhatsApp':
                message.remote_id = providers.send_message(conn, doc.contact, body, token, chosen)
            elif conn.platform == 'Google Business':
                providers.reply_review(conn, doc.contact, body, token)
                message.remote_id = 'reply-' + key
            else:
                message.remote_id = providers.send_meta_reply(conn, doc.contact, body, token)
            message.delivery_status = 'Accepted'
        except providers.ProviderError:
            message.delivery_status = 'Needs review'
        message.save(ignore_permissions=True)
        frappe.db.commit()
    return {'name': message.name, 'delivery_status': message.delivery_status}


@frappe.whitelist(allow_guest=True, methods=['GET', 'POST'])
def meta_webhook(**kwargs):
    config = providers.settings('Meta')
    if frappe.request.method == 'GET':
        verify = config.get_password('webhook_verify_token', raise_exception=False)
        supplied = frappe.form_dict.get('hub.verify_token') or ''
        if not verify or not secrets.compare_digest(verify, supplied) or frappe.form_dict.get('hub.mode') != 'subscribe':
            frappe.throw('Webhook verification failed.', frappe.PermissionError)
        from werkzeug.wrappers import Response
        return Response(str(frappe.form_dict.get('hub.challenge') or ''), status=200, mimetype='text/plain')
    raw = frappe.request.get_data()
    if len(raw) > 1024 * 1024 or not webhook_signature(raw, frappe.request.headers.get('X-Hub-Signature-256'), config.get_password('client_secret')):
        frappe.throw('Invalid webhook signature.', frappe.PermissionError)
    try:
        body = json.loads(raw)
    except ValueError:
        frappe.throw('Invalid webhook body.')
    if not isinstance(body, dict) or not isinstance(body.get('entry', []), list):
        frappe.throw('Invalid webhook body.')
    if body.get('object') in ('page', 'instagram'):
        for entry in body.get('entry', [])[:100]:
            platform = 'Facebook' if body['object'] == 'page' else 'Instagram'
            name = frappe.db.get_value(CONNECTION, {'platform': platform, 'resource_id': str(entry.get('id')), 'enabled': 1}, 'name')
            if not name: continue
            conn = frappe.get_doc(CONNECTION, name)
            if not frappe.db.get_value(CLIENT, conn.client, 'enabled'): continue
            for event in entry.get('messaging', [])[:100]:
                message = event.get('message') or {}
                contact = str((event.get('sender') or {}).get('id') or '')
                if not contact or not message.get('mid') or message.get('is_echo'): continue
                identifier(contact)
                identity = thread_key(name, contact)
                remote_id = 'meta-' + thread_key(name, message['mid'])
                with frappe.cache.lock('esafe:social:thread:' + identity, timeout=30):
                    if frappe.db.exists(MESSAGE, {'remote_id': remote_id}): continue
                    stamp = datetime.fromtimestamp(int(event.get('timestamp') or 0) / 1000, timezone.utc).replace(tzinfo=None)
                    if stamp > now(): continue
                    thread_name = frappe.db.get_value(THREAD, {'identity': identity}, 'name')
                    thread = frappe.get_doc(THREAD, thread_name) if thread_name else frappe.new_doc(THREAD)
                    thread.update(dict(client=conn.client, connection=name, contact=contact, identity=identity, label=contact, state='Open'))
                    if not thread.last_inbound or utc_datetime(thread.last_inbound) < utc_datetime(stamp): thread.last_inbound = stamp
                    thread.save(ignore_permissions=True)
                    row = frappe.new_doc(MESSAGE)
                    row.update(dict(client=conn.client, thread=thread.name, remote_id=remote_id, direction='Inbound', sent_at=stamp,
                        body=message.get('text') or '[Attachment: view in the provider inbox]', delivery_status='Received'))
                    row.save(ignore_permissions=True)
                    frappe.db.commit()
        return {'received': True}
    # Unrelated signed Meta events are acknowledged without changing client data.
    if body.get('object') != 'whatsapp_business_account': return {'received': True}
    for entry in body.get('entry', [])[:100]:
        for change in entry.get('changes', [])[:100]:
            value = change.get('value') or {}
            phone = (value.get('metadata') or {}).get('phone_number_id')
            name = frappe.db.get_value(CONNECTION, {'platform': 'WhatsApp', 'resource_id': phone, 'parent_id': str(entry.get('id')), 'enabled': 1}, 'name') if phone else None
            if not name: continue
            conn = frappe.get_doc(CONNECTION, name)
            if not frappe.db.get_value(CLIENT, conn.client, 'enabled'): continue
            for incoming in value.get('messages', [])[:100]:
                contact, remote_id = incoming.get('from'), incoming.get('id')
                if not contact or not remote_id or not re.fullmatch(r'\d{5,20}', contact): continue
                with frappe.cache.lock('esafe:social:inbound:' + thread_key(name, remote_id), timeout=30):
                    if frappe.db.exists(MESSAGE, {'remote_id': remote_id}): continue
                    identity = thread_key(name, contact)
                    with frappe.cache.lock('esafe:social:thread:' + identity, timeout=30):
                        thread_name = frappe.db.get_value(THREAD, {'identity': identity}, 'name')
                        thread = frappe.get_doc(THREAD, thread_name) if thread_name else frappe.new_doc(THREAD)
                        timestamp = datetime.fromtimestamp(int(incoming.get('timestamp') or 0), timezone.utc).replace(tzinfo=None)
                        if timestamp > now(): continue
                        thread.update(dict(client=conn.client, connection=name, contact=contact, identity=identity, label=contact, state='Open'))
                        if not thread.last_inbound or utc_datetime(thread.last_inbound) < utc_datetime(timestamp): thread.last_inbound = timestamp
                        thread.save(ignore_permissions=True)
                        message = frappe.new_doc(MESSAGE)
                        message.update(dict(client=conn.client, thread=thread.name, remote_id=remote_id, direction='Inbound', sent_at=timestamp,
                            body=(incoming.get('text') or {}).get('body') or '[' + str(incoming.get('type', 'Unsupported message'))[:50] + ']', delivery_status='Received'))
                        message.save(ignore_permissions=True)
                        frappe.db.commit()
            for status in value.get('statuses', [])[:100]:
                remote_id = status.get('id')
                message_name = frappe.db.get_value(MESSAGE, {'remote_id': remote_id, 'client': conn.client, 'direction': 'Outbound'}, 'name') if remote_id else None
                state = status.get('status')
                if message_name and state in ('sent', 'delivered', 'read', 'failed'):
                    current = frappe.db.get_value(MESSAGE, message_name, 'delivery_status')
                    rank = {'Accepted': 0, 'sent': 1, 'delivered': 2, 'read': 3, 'failed': 4}
                    if rank[state] >= rank.get(current, 0): frappe.db.set_value(MESSAGE, message_name, 'delivery_status', state)
    return {'received': True}
