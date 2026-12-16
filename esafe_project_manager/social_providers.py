"""Server-only provider adapters. Endpoints are fixed; tokens are never returned."""
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
import re

import frappe
import requests
from esafe_project_manager.social_rules import identifier


class ProviderError(Exception):
    pass


def request(method, url, token=None, **kwargs):
    headers = kwargs.pop('headers', {})
    if token:
        headers['Authorization'] = 'Bearer ' + token
    try:
        response = requests.request(method, url, headers=headers, timeout=(5, 25), allow_redirects=False, **kwargs)
    except requests.RequestException:
        raise ProviderError('Provider unavailable. Check status before retrying a write.') from None
    if response.status_code not in (200, 201):
        if response.status_code in (401, 403):
            raise ProviderError('Authorization or API access was denied. Reconnect and check approved permissions.')
        if response.status_code == 429:
            raise ProviderError('Provider rate limit reached. Try again later.')
        raise ProviderError('Provider rejected the request (HTTP %s). Check account capabilities and media requirements.' % response.status_code)
    try:
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError
    except ValueError:
        raise ProviderError('Provider returned an invalid response. Check status before retrying.') from None
    error = data.get('error')
    if error and (not isinstance(error, dict) or error.get('code') not in (None, 'ok', 0)):
        raise ProviderError('Provider could not complete the request. Check approved scopes and account eligibility.')
    return data


def settings(provider):
    name = frappe.db.get_value('ESAFE Social Provider', {'provider': provider}, 'name')
    doc = frappe.get_doc('ESAFE Social Provider', name) if name else None
    if not doc or not doc.enabled or not doc.client_id or not doc.get_password('client_secret', raise_exception=False):
        raise ProviderError('Ask a System Manager to enable %s in ESAFE Social Provider settings.' % provider)
    return doc


def graph(config):
    version = config.api_version or 'v27.0'
    if not re.fullmatch(r'v\d+\.\d+', version):
        raise ProviderError('Configure a valid Meta Graph API version.')
    return 'https://graph.facebook.com/' + version + '/'


def oauth_url(provider, platform, config, redirect, state, challenge):
    args = {'client_id': config.client_id, 'redirect_uri': redirect, 'state': state, 'response_type': 'code'}
    if provider == 'Google':
        args.update(scope=('openid email https://www.googleapis.com/auth/business.manage' if platform == 'Google Business' else
            'openid email https://www.googleapis.com/auth/analytics.readonly https://www.googleapis.com/auth/webmasters.readonly'),
            access_type='offline', prompt='consent select_account', code_challenge=challenge, code_challenge_method='S256')
        return 'https://accounts.google.com/o/oauth2/v2/auth?' + urlencode(args)
    if provider == 'TikTok':
        args.pop('client_id')
        scope = 'video.publish' if config.get('tiktok_direct_post') else 'video.upload'
        args.update(client_key=config.client_id, scope='user.info.basic,video.list,' + scope,
                    code_challenge=challenge, code_challenge_method='S256')
        return 'https://www.tiktok.com/v2/auth/authorize/?' + urlencode(args)
    scopes = 'pages_show_list,pages_read_engagement,pages_manage_posts,pages_manage_metadata'
    if platform == 'Instagram':
        scopes += ',instagram_basic,instagram_content_publish,instagram_manage_comments,instagram_manage_messages'
    if platform == 'Facebook':
        scopes += ',pages_messaging,pages_manage_engagement'
    args['scope'] = scopes
    return 'https://www.facebook.com/' + (config.api_version or 'v27.0') + '/dialog/oauth?' + urlencode(args)


def exchange(provider, config, code, redirect, verifier):
    data = {'client_id': config.client_id, 'client_secret': config.get_password('client_secret'),
            'code': code, 'redirect_uri': redirect, 'grant_type': 'authorization_code'}
    if provider == 'Meta':
        return request('GET', graph(config) + 'oauth/access_token', params=data)
    data['code_verifier'] = verifier
    if provider == 'TikTok':
        data['client_key'] = data.pop('client_id')
        return request('POST', 'https://open.tiktokapis.com/v2/oauth/token/', data=data)
    return request('POST', 'https://oauth2.googleapis.com/token', data=data)


def save_token(doc, token):
    if not token.get('access_token'):
        raise ProviderError('Provider did not return an access token. Authorize again.')
    doc.access_token = token['access_token']
    if token.get('refresh_token'):
        doc.refresh_token = token['refresh_token']
    expires = int(token.get('expires_in') or 3600)
    doc.expires_at = (datetime.now(timezone.utc) + timedelta(seconds=expires)).replace(tzinfo=None)
    doc.scopes = str(token.get('scope') or '')[:2000]
    doc.remote_subject = token.get('open_id') or doc.remote_subject


def access_token(doc):
    with frappe.cache.lock('esafe:social:token:' + doc.name, timeout=60):
        doc.reload()
        return _access_token(doc)


def _access_token(doc):
    from esafe_project_manager.social_rules import utc_datetime
    if not doc.enabled or doc.status == 'Disconnected':
        raise ProviderError('This connection is disconnected.')
    config = settings(doc.provider)
    if doc.expires_at and utc_datetime(doc.expires_at) <= datetime.now(timezone.utc) + timedelta(minutes=2):
        refresh = doc.get_password('refresh_token', raise_exception=False)
        if doc.provider == 'Meta' or not refresh:
            raise ProviderError('Authorization expired. Reconnect this account.')
        args = {'client_id': config.client_id, 'client_secret': config.get_password('client_secret'),
                'refresh_token': refresh, 'grant_type': 'refresh_token'}
        url = 'https://oauth2.googleapis.com/token'
        if doc.provider == 'TikTok':
            args['client_key'] = args.pop('client_id')
            url = 'https://open.tiktokapis.com/v2/oauth/token/'
        save_token(doc, request('POST', url, data=args))
        doc.save(ignore_permissions=True)
    token = doc.get_password('access_token', raise_exception=False)
    if not token:
        raise ProviderError('Connect this account first.')
    return token


def discover(doc, token):
    config = settings(doc.provider)
    if doc.platform in ('Facebook', 'Instagram'):
        pages, after = [], None
        for _ in range(10):
            params = {'fields': 'id,name,access_token,instagram_business_account{id,username}', 'limit': 100}
            if after: params['after'] = after
            result = request('GET', graph(config) + 'me/accounts', token, params=params)
            for page in result.get('data', []):
                if doc.platform == 'Instagram':
                    ig = page.get('instagram_business_account') or {}
                    if ig.get('id'):
                        pages.append({'id': ig['id'], 'label': ig.get('username') or page['name'],
                                      'parent': page['id'], '_token': page.get('access_token')})
                else:
                    pages.append({'id': page['id'], 'label': page['name'], '_token': page.get('access_token')})
            after = result.get('paging', {}).get('cursors', {}).get('after') if result.get('paging', {}).get('next') else None
            if not after: break
        return pages
    if doc.platform == 'TikTok':
        result = request('GET', 'https://open.tiktokapis.com/v2/user/info/', token,
                         params={'fields': 'open_id,display_name,avatar_url'})['data']['user']
        return [{'id': result['open_id'], 'label': result['display_name']}]
    if doc.platform == 'Google Business':
        accounts = request('GET', 'https://mybusinessaccountmanagement.googleapis.com/v1/accounts', token).get('accounts', [])
        resources = []
        for account in accounts[:100]:
            account_id = account['name'].split('/')[-1]
            identifier(account_id)
            page_token = None
            for _ in range(10):
                params = {'readMask': 'name,title,storefrontAddress', 'pageSize': 100}
                if page_token: params['pageToken'] = page_token
                result = request('GET', 'https://mybusinessbusinessinformation.googleapis.com/v1/accounts/' + account_id + '/locations', token, params=params)
                resources.extend({'id': loc['name'].split('/')[-1], 'parent': account_id, 'label': loc.get('title') or loc['name']} for loc in result.get('locations', []))
                page_token = result.get('nextPageToken')
                if not page_token: break
        return resources
    if doc.platform == 'Website':
        resources, page_token = [], None
        for _ in range(10):
            result = request('GET', 'https://analyticsadmin.googleapis.com/v1beta/accountSummaries', token,
                             params={'pageSize': 200, **({'pageToken': page_token} if page_token else {})})
            for account in result.get('accountSummaries', []):
                resources.extend({'id': prop['property'].split('/')[-1], 'label': 'GA4 · ' + prop.get('displayName', prop['property']), 'parent': 'GA4'}
                                 for prop in account.get('propertySummaries', []))
            page_token = result.get('nextPageToken')
            if not page_token: break
        sites = request('GET', 'https://www.googleapis.com/webmasters/v3/sites', token)
        resources.extend({'id': site['siteUrl'], 'label': 'Search Console · ' + site['siteUrl'], 'parent': 'Search Console'}
                         for site in sites.get('siteEntry', []))
        return resources
    if doc.platform == 'WhatsApp':
        identifier(doc.resource_id)
        result = request('GET', graph(config) + doc.resource_id, token,
                         params={'fields': 'id,display_phone_number,verified_name'})
        return [{'id': result['id'], 'label': result.get('verified_name') or result.get('display_phone_number') or result['id'], 'parent': doc.parent_id}]
    raise ProviderError('Unsupported provider.')


def check(doc, token):
    config = settings(doc.provider)
    if doc.platform == 'Website':
        if doc.parent_id == 'GA4':
            identifier(doc.resource_id)
            return request('POST', 'https://analyticsdata.googleapis.com/v1beta/properties/' + doc.resource_id + ':runReport', token,
                json={'dateRanges': [{'startDate': '28daysAgo', 'endDate': 'yesterday'}],
                      'metrics': [{'name': 'activeUsers'}, {'name': 'sessions'}, {'name': 'screenPageViews'}]})
        from urllib.parse import quote
        return request('POST', 'https://www.googleapis.com/webmasters/v3/sites/' + quote(doc.resource_id, safe='') + '/searchAnalytics/query', token,
            json={'startDate': (datetime.now(timezone.utc) - timedelta(days=28)).date().isoformat(),
                  'endDate': (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat(), 'rowLimit': 1})
    if doc.platform == 'Google Business':
        identifier(doc.resource_id)
        return request('GET', 'https://mybusinessbusinessinformation.googleapis.com/v1/locations/' + doc.resource_id, token,
                       params={'readMask': 'name,title,websiteUri'})
    if doc.platform == 'TikTok':
        if not config.get('tiktok_direct_post'):
            return request('GET', 'https://open.tiktokapis.com/v2/user/info/', token,
                           params={'fields': 'open_id,display_name,avatar_url'})
        return request('POST', 'https://open.tiktokapis.com/v2/post/publish/creator_info/query/', token, json={})
    identifier(doc.resource_id)
    fields = 'id,username,media_count' if doc.platform == 'Instagram' else 'id,name'
    if doc.platform == 'WhatsApp': fields = 'id,display_phone_number,verified_name,quality_rating'
    return request('GET', graph(config) + doc.resource_id, token, params={'fields': fields})


def publish(doc, payload, token):
    config = settings(doc.provider)
    caption, media = payload['caption'], payload.get('asset_url')
    identifier(doc.resource_id)
    if doc.platform == 'Facebook':
        if media:
            result = request('POST', graph(config) + doc.resource_id + '/photos', token,
                             data={'url': media, 'caption': caption, 'published': 'true'})
        else:
            result = request('POST', graph(config) + doc.resource_id + '/feed', token, data={'message': caption})
        return {'state': 'Published', 'id': result.get('post_id') or result['id']}
    if doc.platform == 'Instagram':
        result = request('POST', graph(config) + doc.resource_id + '/media', token,
                         data={'image_url': media, 'caption': caption})
        return {'state': 'Processing', 'id': result['id']}
    if doc.platform == 'Google Business':
        identifier(doc.parent_id)
        body = {'languageCode': 'en', 'summary': caption, 'topicType': 'STANDARD'}
        if media: body['media'] = [{'mediaFormat': 'PHOTO', 'sourceUrl': media}]
        result = request('POST', 'https://mybusiness.googleapis.com/v4/accounts/' + doc.parent_id + '/locations/' + doc.resource_id + '/localPosts', token, json=body)
        return {'state': 'Published', 'id': result['name'], 'url': result.get('searchUrl')}
    if doc.platform == 'TikTok':
        options = payload['options']
        if options.get('mode') == 'draft':
            result = request('POST', 'https://open.tiktokapis.com/v2/post/publish/inbox/video/init/', token,
                             json={'source_info': {'source': 'PULL_FROM_URL', 'video_url': media}})
            return {'state': 'Processing', 'id': result['data']['publish_id']}
        if not config.get('tiktok_direct_post'):
            raise ProviderError('TikTok Direct Post is disabled. Schedule a draft upload instead.')
        creator = check(doc, token).get('data') or {}
        if options['privacy_level'] not in creator.get('privacy_level_options', []):
            raise ProviderError('TikTok visibility is no longer permitted. Refresh the connection and review the post.')
        result = request('POST', 'https://open.tiktokapis.com/v2/post/publish/video/init/', token, json={
            'post_info': {'title': caption, 'privacy_level': options['privacy_level'], 'disable_duet': True,
                          'disable_comment': True, 'disable_stitch': True},
            'source_info': {'source': 'PULL_FROM_URL', 'video_url': media}})
        return {'state': 'Processing', 'id': result['data']['publish_id']}
    raise ProviderError('This platform cannot publish posts.')


def poll(doc, remote_id, token):
    config = settings(doc.provider)
    if doc.platform == 'TikTok':
        result = request('POST', 'https://open.tiktokapis.com/v2/post/publish/status/fetch/', token, json={'publish_id': remote_id})['data']
        if result.get('status') == 'PUBLISH_COMPLETE':
            ids = result.get('publicaly_available_post_id') or []
            return {'state': 'Published', 'id': str(ids[0]) if ids else remote_id}
        if result.get('status') == 'SEND_TO_USER_INBOX':
            return {'state': 'Awaiting creator', 'id': remote_id}
        if result.get('status') == 'FAILED':
            raise ProviderError('TikTok rejected this post. Review it in TikTok before creating a new delivery.')
        return {'state': 'Processing', 'id': remote_id}
    identifier(remote_id)
    result = request('GET', graph(config) + remote_id, token, params={'fields': 'status_code'})
    if result.get('status_code') == 'FINISHED':
        result = request('POST', graph(config) + doc.resource_id + '/media_publish', token, data={'creation_id': remote_id})
        return {'state': 'Published', 'id': result['id']}
    if result.get('status_code') in ('ERROR', 'EXPIRED'):
        raise ProviderError('Instagram media processing failed. Review the creative before submitting a new delivery.')
    return {'state': 'Processing', 'id': remote_id}


def whatsapp_templates(doc, token):
    identifier(doc.parent_id)
    return request('GET', graph(settings('Meta')) + doc.parent_id + '/message_templates', token,
                   params={'fields': 'name,status,language,components', 'limit': 100}).get('data', [])


def send_message(doc, contact, body, token, template=None):
    identifier(doc.resource_id)
    payload = {'messaging_product': 'whatsapp', 'to': contact, 'type': 'text', 'text': {'body': body}}
    if template:
        payload.update(type='template', template=template)
        payload.pop('text')
    result = request('POST', graph(settings('Meta')) + doc.resource_id + '/messages', token, json=payload)
    return result['messages'][0]['id']


def subscribe(doc, token):
    """Subscribe only the selected Page; Instagram uses its linked Page."""
    page = doc.parent_id if doc.platform == 'Instagram' else doc.resource_id
    identifier(page)
    return request('POST', graph(settings('Meta')) + page + '/subscribed_apps', token,
                   data={'subscribed_fields': 'messages,messaging_postbacks'})


def send_meta_reply(doc, contact, body, token):
    identifier(doc.resource_id); identifier(contact)
    payload = {'recipient': {'id': contact}, 'message': {'text': body}}
    if doc.platform == 'Facebook': payload['messaging_type'] = 'RESPONSE'
    page = doc.parent_id if doc.platform == 'Instagram' else doc.resource_id
    identifier(page)
    result = request('POST', graph(settings('Meta')) + page + '/messages', token, json=payload)
    return result['message_id']


def reviews(doc, token):
    identifier(doc.parent_id); identifier(doc.resource_id)
    return request('GET', 'https://mybusiness.googleapis.com/v4/accounts/' + doc.parent_id + '/locations/' + doc.resource_id + '/reviews',
                   token, params={'pageSize': 50, 'orderBy': 'updateTime desc'}).get('reviews', [])


def reply_review(doc, review_id, body, token):
    identifier(doc.parent_id); identifier(doc.resource_id); identifier(review_id)
    request('PUT', 'https://mybusiness.googleapis.com/v4/accounts/' + doc.parent_id + '/locations/' + doc.resource_id +
            '/reviews/' + review_id + '/reply', token, json={'comment': body})
    return 'review-reply-' + review_id
