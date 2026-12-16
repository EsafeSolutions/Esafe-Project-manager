"""Integration boundaries with a fake Frappe database and mocked provider transport."""
import base64
from contextlib import nullcontext
import hashlib
import hmac
import importlib.util
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlparse

from esafe_project_manager.social_rules import public_url, reply_window, thread_key, validate_post, webhook_signature

ROOT = Path(__file__).resolve().parents[1]


class Row(dict):
    __getattr__ = dict.get
    __setattr__ = dict.__setitem__


class Denied(Exception): pass
class Missing(Exception): pass


class Rules(unittest.TestCase):
    def test_media_host_allowlist_and_public_urls(self):
        self.assertEqual(public_url('https://cdn.example.com/video.mp4', 'cdn.example.com'), 'https://cdn.example.com/video.mp4')
        for value in ('http://cdn.example.com/a', 'https://localhost/a', 'https://127.0.0.1/a', 'https://169.254.169.254/a',
                      'https://user:secret@cdn.example.com/a', 'https://cdn.example.com.evil.test/a', 'https://cdn.example.com:8443/a'):
            with self.assertRaises(ValueError): public_url(value, 'cdn.example.com')

    def test_reply_window_is_utc_and_excludes_boundary_future_and_missing(self):
        self.assertTrue(reply_window('2026-12-16T09:00:00+05:30', '2026-12-17T03:29:59Z'))
        self.assertFalse(reply_window('2026-12-16T03:30:00Z', '2026-12-17T03:30:00Z'))
        self.assertFalse(reply_window('2026-12-18T03:30:00Z', '2026-12-17T03:30:00Z'))
        self.assertFalse(reply_window(None))

    def test_signatures_are_exact_and_body_sensitive(self):
        raw = b'{"entry":[]}'
        signature = 'sha256=' + hmac.new(b'secret', raw, hashlib.sha256).hexdigest()
        self.assertTrue(webhook_signature(raw, signature, 'secret'))
        self.assertFalse(webhook_signature(raw + b' ', signature, 'secret'))
        self.assertFalse(webhook_signature(raw, signature, 'wrong'))
        self.assertFalse(webhook_signature(raw, signature, ''))

    def test_tiktok_requires_explicit_visibility_consent_and_media(self):
        post = {'caption': 'Video', 'asset_url': 'https://cdn.example.com/video.mp4'}
        with self.assertRaises(ValueError): validate_post('TikTok', post, 'cdn.example.com')
        self.assertEqual(validate_post('TikTok', post, 'cdn.example.com', {'privacy_level': 'SELF_ONLY', 'consent': True})['caption'], 'Video')
        with self.assertRaises(ValueError): validate_post('TikTok', post, 'cdn.example.com', {'privacy_level': 'SELF_ONLY', 'consent': 'true'})
        with self.assertRaises(ValueError): validate_post('Instagram', {'caption': 'Caption'}, 'cdn.example.com')
        with self.assertRaises(ValueError): validate_post('WhatsApp', post, 'cdn.example.com')

    def test_conversation_keys_are_connection_scoped(self):
        self.assertNotEqual(thread_key('client-one-number', '123456'), thread_key('client-two-number', '123456'))


class SocialService(unittest.TestCase):
    def setUp(self):
        self.rows = {}
        self.cache = {}
        f = self.f = types.ModuleType('frappe')
        f.session = Row(user='manager@example.test', sid='session-one')
        f.PermissionError, f.DoesNotExistError = Denied, Missing
        f.local = Row(response={})
        f.whitelist = lambda **kw: lambda fn: fn
        f.parse_json = lambda value: json.loads(value) if isinstance(value, str) else value
        f.get_roles = lambda: ['Projects Manager']
        def throw(msg, exc=ValueError): raise exc(msg)
        f.throw = throw
        f.get_doc = lambda dt, name: self.rows[(dt, name)]
        f.new_doc = self.new_doc
        f.get_all = lambda *a, **kw: []
        f.db = Row(get_value=Mock(return_value=None), exists=Mock(return_value=False), commit=Mock(), rollback=Mock(), set_value=Mock())
        f.cache = Row(lock=lambda *a, **kw: nullcontext(), set_value=lambda k,v,**kw: self.cache.update({k:v}),
                      get_value=lambda k:self.cache.get(k), delete_value=lambda k:self.cache.pop(k, None))
        f.set_user = lambda user: setattr(f.session, 'user', user)
        f.enqueue = Mock()
        f.request = Row(method='POST', headers={}, get_data=lambda: b'{}')
        f.form_dict = {}
        api = types.ModuleType('esafe_project_manager.api')
        api.require_access = lambda: None
        api._company = lambda name: name
        api._read = lambda dt,name: self.rows[(dt,name)]
        api._payload = lambda data: json.loads(data) if isinstance(data, str) else data
        utils = types.ModuleType('frappe.utils'); utils.get_url = lambda: 'https://erp.example'
        requests = types.ModuleType('requests')
        requests.request = Mock()
        requests.RequestException = type('RequestException', (Exception,), {})
        self.requests = requests
        self.patches = patch.dict(sys.modules, {'frappe': f, 'frappe.utils': utils, 'esafe_project_manager.api': api, 'requests': requests})
        self.patches.start()
        self.providers = self.load('esafe_project_manager.social_providers', 'social_providers.py')
        self.provider_patch = patch.dict(sys.modules, {'esafe_project_manager.social_providers': self.providers})
        self.provider_patch.start()
        import esafe_project_manager
        self.attribute_patch = patch.object(esafe_project_manager, 'social_providers', self.providers, create=True)
        self.attribute_patch.start()
        self.social = self.load('social_under_test', 'social.py')
        self.client = self.new_doc('ESAFE Social Client')
        self.client.update(name='CLIENT-A', enabled=1, company='COMPANY', customer='CUSTOMER-A', members=json.dumps([f.session.user]), projects='["PROJECT-A"]')
        self.rows[('ESAFE Social Client', 'CLIENT-A')] = self.client
        self.conn = self.new_doc('ESAFE Social Connection')
        self.conn.update(name='CONN-A', client='CLIENT-A', provider='Meta', platform='Facebook', status='Connected', enabled=1,
                         resource_id='PAGE-A', parent_id='', access_token='secret-access', refresh_token='secret-refresh', resources='[]', metrics='{}')
        self.rows[('ESAFE Social Connection', 'CONN-A')] = self.conn
        self.config = Row(provider='Meta', enabled=1, client_id='app-id', api_version='v27.0', media_domains='cdn.example.com')
        self.config.get_password = lambda *a, **kw: 'app-secret'
        self.providers.settings = Mock(return_value=self.config)
        self.post = self.new_doc('ESAFE Social Post')
        self.post.update(name='POST-A', project='PROJECT-A', company='COMPANY', platform='Facebook', status='Ready', caption='Reviewed caption', asset_url='')
        self.rows[('ESAFE Social Post', 'POST-A')] = self.post

    def tearDown(self):
        self.attribute_patch.stop(); self.provider_patch.stop(); self.patches.stop()

    @staticmethod
    def load(name, path):
        spec = importlib.util.spec_from_file_location(name, ROOT / 'esafe_project_manager' / path)
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module); return module

    def new_doc(self, doctype):
        row = Row(doctype=doctype, name='NEW-' + str(len(self.rows)), modified='revision', state='Queued', attempts=0)
        def save(**kw):
            self.rows[(doctype, row.name)] = row
            return row
        row.save = Mock(side_effect=save); row.reload = Mock(); row.check_permission = Mock()
        row.as_dict = lambda: {k:v for k,v in row.items() if not callable(v)}
        row.get_password = lambda key, **kw: row.get(key)
        return row

    def test_client_membership_is_checked_before_connection_data(self):
        self.f.session.user = 'other-client@example.test'
        with self.assertRaises(Denied): self.social.workspace('CLIENT-A')
        with self.assertRaises(Denied): self.social.check_connection('CONN-A')
        self.requests.request.assert_not_called()

    def test_client_save_requires_customer_before_creating_records(self):
        with self.assertRaisesRegex(ValueError, 'ERPNext Customer'):
            self.social.save_client({'title':'Client', 'company':'COMPANY', 'customer':''})
        self.assertFalse(any(dt == 'ESAFE Social Client' and name != 'CLIENT-A' for dt, name in self.rows))

    def test_client_projects_must_match_customer(self):
        customer = self.new_doc('Customer')
        self.rows[('Customer', 'CUSTOMER-A')] = customer
        project = self.new_doc('Project')
        project.update(company='COMPANY', customer='CUSTOMER-B')
        self.rows[('Project', 'PROJECT-A')] = project
        with self.assertRaisesRegex(ValueError, 'selected customer'):
            self.social.save_client({'title':'Client', 'company':'COMPANY', 'customer':'CUSTOMER-A', 'projects':['PROJECT-A']})

    def test_existing_customer_link_cannot_be_reassigned(self):
        self.client.customer = 'CUSTOMER-A'
        with self.assertRaisesRegex(ValueError, 'cannot be changed'):
            self.social.save_client({'title':'Client', 'company':'COMPANY', 'customer':'CUSTOMER-B'}, name='CLIENT-A', modified='revision')

    def test_token_fields_never_appear_in_connection_response(self):
        result = json.dumps(self.social.connection_data(self.conn))
        for secret in ('secret-access', 'secret-refresh', 'access_token', 'refresh_token'):
            self.assertNotIn(secret, result)

    def test_discovery_does_not_persist_page_access_tokens_in_resource_json(self):
        self.providers.discover = Mock(return_value=[{'id': 'PAGE', 'label': 'Page', '_token': 'sensitive-page-token'}])
        result = self.social.discover('CONN-A')
        self.assertNotIn('sensitive-page-token', self.conn.resources)
        self.assertNotIn('_token', json.dumps(result))

    def test_expired_message_window_rejects_free_text_before_remote_send(self):
        thread = self.new_doc('ESAFE Social Thread')
        thread.update(name='THREAD-A', client='CLIENT-A', connection='CONN-A', contact='12345', last_inbound='2020-01-01')
        self.rows[('ESAFE Social Thread', thread.name)] = thread
        self.conn.platform = 'WhatsApp'
        with self.assertRaisesRegex(ValueError, '24-hour'):
            self.social.reply(thread.name, 'Reply text', 'message-one')
        self.requests.request.assert_not_called()

    def test_signed_whatsapp_webhook_routes_only_matching_waba_and_deduplicates(self):
        self.conn.update(platform='WhatsApp', resource_id='PHONE', parent_id='WABA')
        payload = {'object':'whatsapp_business_account', 'entry':[{'id':'WABA', 'changes':[{'value':{
            'metadata':{'phone_number_id':'PHONE'}, 'messages':[{'id':'wamid.1','from':'94771234567',
                'timestamp':'1760000000','type':'text','text':{'body':'Customer message'}}]}}]}]}
        raw = json.dumps(payload).encode()
        self.f.request.get_data = lambda: raw
        self.f.request.headers = {'X-Hub-Signature-256':'sha256=' + hmac.new(b'app-secret', raw, hashlib.sha256).hexdigest()}
        def find(dt, filters, field='name', **kwargs):
            if dt == 'ESAFE Social Client' and isinstance(filters, str): return True
            for (doctype, name), row in self.rows.items():
                if dt == doctype and isinstance(filters, dict) and all(row.get(k) == v for k,v in filters.items()):
                    return row.get(field)
            return None
        self.f.db.get_value.side_effect = find
        self.f.db.exists.side_effect = lambda dt, filters: bool(find(dt, filters))
        self.social.meta_webhook(); self.social.meta_webhook()
        messages = [r for (dt, _), r in self.rows.items() if dt == 'ESAFE Social Message']
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0].client, 'CLIENT-A')
        self.assertEqual(messages[0].body, 'Customer message')

    def test_instagram_reply_uses_linked_page_endpoint(self):
        self.conn.update(platform='Instagram', parent_id='LINKED-PAGE')
        self.requests.request.return_value = Row(status_code=200, json=lambda: {'message_id':'MESSAGE'})
        self.assertEqual(self.providers.send_meta_reply(self.conn, '12345', 'Hello', 'page-token'), 'MESSAGE')
        self.assertEqual(self.requests.request.call_args.args[1], 'https://graph.facebook.com/v27.0/LINKED-PAGE/messages')

    def test_tiktok_default_upload_is_draft_and_never_claims_published(self):
        self.conn.platform = 'TikTok'
        self.requests.request.return_value = Row(status_code=200, json=lambda: {'data':{'publish_id':'DRAFT'}, 'error':{'code':'ok'}})
        result = self.providers.publish(self.conn, {'caption':'Caption', 'asset_url':'https://cdn.example.com/video.mp4', 'options':{'mode':'draft'}}, 'token')
        self.assertEqual(result['state'], 'Processing')
        self.assertIn('/inbox/video/init/', self.requests.request.call_args.args[1])
        self.requests.request.return_value = Row(status_code=200, json=lambda: {'data':{'status':'SEND_TO_USER_INBOX'}, 'error':{'code':'ok'}})
        self.assertEqual(self.providers.poll(self.conn, 'DRAFT', 'token')['state'], 'Awaiting creator')

    def test_oauth_state_is_session_bound_single_use_and_uses_pkce(self):
        result = self.social.connect('CLIENT-A', 'TikTok')
        args = parse_qs(urlparse(result['url']).query)
        saved = next(iter(self.cache.values()))
        challenge = base64.urlsafe_b64encode(hashlib.sha256(saved['verifier'].encode()).digest()).decode().rstrip('=')
        self.assertEqual(args['code_challenge'], [challenge])
        self.f.session.sid = 'another-session'
        with self.assertRaisesRegex(ValueError, 'another session'):
            self.social.oauth_callback(state=args['state'][0], error='access_denied')
        self.f.session.sid = 'session-one'
        self.social.oauth_callback(state=args['state'][0], error='access_denied')
        with self.assertRaisesRegex(ValueError, 'expired'):
            self.social.oauth_callback(state=args['state'][0], error='access_denied')

    def test_cross_client_post_cannot_be_scheduled(self):
        self.post.project = 'PROJECT-B'
        with self.assertRaisesRegex(ValueError, 'Link this post project'):
            self.social.schedule_post('CONN-A', 'POST-A', '2099-01-01T10:00', 'request-one')
        self.requests.request.assert_not_called()

    def test_duplicate_schedule_returns_existing_job_without_another_write(self):
        existing = Row(name='DELIVERY-A', connection='CONN-A', post='POST-A')
        self.f.db.get_value.return_value = existing
        result = self.social.schedule_post('CONN-A', 'POST-A', '2099-01-01T10:00', 'request-one')
        self.assertEqual(result['name'], 'DELIVERY-A')
        self.requests.request.assert_not_called()

    def test_webhook_rejects_invalid_signature_before_db_lookup(self):
        with self.assertRaises(Denied): self.social.meta_webhook()
        self.f.db.get_value.assert_not_called()

    def test_webhook_verification_returns_raw_challenge(self):
        self.f.request.method = 'GET'
        self.f.form_dict = {'hub.verify_token':'app-secret', 'hub.mode':'subscribe', 'hub.challenge':'12345'}
        wrappers = types.ModuleType('werkzeug.wrappers')
        wrappers.Response = lambda value, **kw: Row(data=value, **kw)
        with patch.dict(sys.modules, {'werkzeug.wrappers': wrappers}):
            response = self.social.meta_webhook()
        self.assertEqual(response.data, '12345')
        self.assertEqual(response.mimetype, 'text/plain')

    def test_provider_http_errors_hide_response_body_and_credentials(self):
        self.requests.request.return_value = Row(status_code=403, text='secret-access', json=lambda: {'error':'private'})
        with self.assertRaises(self.providers.ProviderError) as caught:
            self.providers.request('GET', 'https://graph.facebook.com/v27.0/me', 'secret-access')
        self.assertNotIn('secret-access', str(caught.exception))
        self.assertFalse(self.requests.request.call_args.kwargs['allow_redirects'])

    def test_inflight_delivery_is_not_blindly_retried(self):
        job = self.new_doc('ESAFE Social Delivery')
        job.update(name='DELIVERY-A', client='CLIENT-A', connection='CONN-A', post='POST-A', requested_by=self.f.session.user,
                   state='Sending', run_at='2020-01-01', payload='{}')
        self.rows[('ESAFE Social Delivery', job.name)] = job
        self.f.db.get_value.return_value = True
        self.providers.publish = Mock()
        self.social.deliver(job.name)
        self.providers.publish.assert_not_called()
        self.assertEqual(self.f.session.user, 'manager@example.test')

    def test_post_edit_after_scheduling_prevents_publication(self):
        job = self.new_doc('ESAFE Social Delivery')
        job.update(name='DELIVERY-A', client='CLIENT-A', connection='CONN-A', post='POST-A', requested_by=self.f.session.user,
                   state='Queued', run_at='2020-01-01', payload=json.dumps({'caption':'Previous caption', 'asset_url':'', 'options':{}}))
        self.rows[('ESAFE Social Delivery', job.name)] = job
        self.f.db.get_value.return_value = True
        self.providers.publish = Mock()
        self.social.deliver(job.name)
        self.providers.publish.assert_not_called()
        self.f.db.set_value.assert_called_once()
        self.assertEqual(self.f.db.set_value.call_args.args[2]['state'], 'Failed')

    def test_network_failure_during_publish_needs_review_and_was_committed_before_send(self):
        job = self.new_doc('ESAFE Social Delivery')
        job.update(name='DELIVERY-A', client='CLIENT-A', connection='CONN-A', post='POST-A', requested_by=self.f.session.user,
                   state='Queued', run_at='2020-01-01', payload=json.dumps({'caption':'Reviewed caption', 'asset_url':'', 'options':{}}))
        self.rows[('ESAFE Social Delivery', job.name)] = job
        self.f.db.get_value.return_value = True
        def fail(*args):
            self.assertTrue(self.f.db.commit.called)
            self.assertEqual(job.state, 'Sending')
            raise self.providers.ProviderError('Network timeout')
        self.providers.publish = Mock(side_effect=fail)
        self.social.deliver(job.name)
        self.assertEqual(job.state, 'Needs review')


if __name__ == '__main__': unittest.main()
