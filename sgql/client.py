import os
from urllib.parse import urljoin, urlsplit
from uuid import UUID
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE = 'https://api.sendgrid.com'
SEGMENTS = '/v3/marketing/segments/2.0'
AUTOMATIONS = '/v3/marketing/stats/automations'
SUBUSERS = ('plx_m', 'drm_m', 'psw_m', 'ssc_m')


class SendGridError(RuntimeError):
    pass


class SendGrid:
    def __init__(self, subuser):
        if subuser not in SUBUSERS:
            raise ValueError(f'Unknown subuser: {subuser}')
        self.subuser = subuser
        key_name = f'SENDGRID_{subuser.upper()}_API_KEY'
        key = os.environ.get(key_name, '').strip()
        if not key:
            raise ValueError(f'Set {key_name} before making API calls.')
        self.session = requests.Session()
        self.session.headers.update({'Authorization': f'Bearer {key}', 'Accept': 'application/json'})
        retry = Retry(total=3, connect=0, read=0, status=3, backoff_factor=1,
                      status_forcelist=(429, 500, 502, 503, 504), allowed_methods={'GET'},
                      respect_retry_after_header=True, raise_on_status=False)
        self.session.mount('https://', HTTPAdapter(max_retries=retry))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.session.close()

    def request(self, method, path, **kwargs):
        url = urljoin(BASE + '/', path)
        parsed = urlsplit(url)
        if parsed.scheme != 'https' or parsed.netloc != 'api.sendgrid.com' or not parsed.path.startswith('/v3/'):
            raise SendGridError('Refusing unexpected API or pagination URL.')
        response = self.session.request(method, url, timeout=(10, 60), allow_redirects=False, **kwargs)
        if not 200 <= response.status_code < 300:
            raise SendGridError(f'{self.subuser}: {method} {parsed.path}: HTTP {response.status_code}: {response.text[:1000]}')
        return response.json()

    def pages(self, path, **params):
        seen = set()
        while path:
            marker = urljoin(BASE, path)
            if marker in seen:
                raise SendGridError('Repeated pagination URL.')
            seen.add(marker)
            data = self.request('GET', path, params=params or None)
            if not isinstance(data.get('results'), list):
                raise SendGridError('Expected results array; export aborted.')
            yield from data['results']
            path = (data.get('_metadata') or {}).get('next')
            params = {}

    def segments(self):
        return self.pages(SEGMENTS)

    def segment(self, segment_id):
        return self.request('GET', f'{SEGMENTS}/{UUID(segment_id)}', params={'contacts_sample': 'false'})

    def create(self, name, sql, parent_list=None):
        #TODO: Add additional constraints for biz logic
        if not 1 <= len(name.strip()) <= 100:
            raise ValueError('Segment name must contain 1–100 characters.')
        payload = {'name': name.strip(), 'query_dsl': sql}
        if parent_list:
            payload['parent_list_ids'] = [str(UUID(parent_list))]
        return self.request('POST', SEGMENTS, json=payload)

    def fields(self):
        return self.request('GET', '/v3/marketing/field_definitions')

    def automation_ids(self):
        return self.pages(AUTOMATIONS, page_size=50)

    def automation_steps(self, automation_id, start, end):
        return self.pages(f'{AUTOMATIONS}/{UUID(automation_id)}', page_size=50,
                          group_by='step_id', aggregated_by='total', start_date=start, end_date=end)
