import csv
import json
import logging
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

log = logging.getLogger(__name__)

def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')

def write_csv(path, columns, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

def export_segments(client, path):
    rows = []
    sql_dir = path / 'sql'
    sql_dir.mkdir()
    for item in client.segments():
        sid = str(UUID(item['id']))
        detail = client.segment(sid)
        query = detail.get('query_dsl')
        if not isinstance(query, str) or not query.strip():
            raise ValueError(f'Missing query for {sid}; snapshot aborted.')
        version = str(detail.get('query_version') or item.get('query_version') or 'unknown')
        extension = 'sql' if version == '2' else 'txt'
        filename = f'{sid}.{extension}'
        (sql_dir / filename).write_text(query + '\n', encoding='utf-8')
        rows.append({'subuser': client.subuser, 'id': sid, 'name': detail.get('name', item.get('name')),
                     'created_at': detail.get('created_at', item.get('created_at')),
                     'updated_at': detail.get('updated_at', item.get('updated_at')),
                     'query': query, 'query_version': version,
                     'contacts_count': detail.get('contacts_count'),
                     'parent_list_ids': detail.get('parent_list_ids', item.get('parent_list_ids', [])),
                     'validation': (detail.get('status') or {}).get('query_validation'),
                     'query_file': f'sql/{filename}'})
    columns = ['subuser', 'id', 'name', 'created_at', 'updated_at', 'query', 'query_version',
               'contacts_count', 'parent_list_ids', 'validation', 'query_file']
    write_csv(path / 'segments.csv', columns, rows)
    write_json(path / 'segments.json', rows)
    return len(rows)


def export_automations(client, path, start, end):
    rows = []
    ids = sorted({str(UUID(item['id'])) for item in client.automation_ids()})
    for aid in ids:
        steps = sorted({str(UUID(item['step_id'])) for item in client.automation_steps(aid, start, end)
                        if item.get('step_id') not in (None, '', 'all')})
        if not steps:
            log.warning('%s: no step IDs returned for %s in selected range', client.subuser, aid)
        for step in steps or ['']:
            rows.append({'subuser': client.subuser, 'automation_id': aid, 'step_id': step,
                         'start_date': start, 'end_date': end})
    write_csv(path / 'automations.csv', ['subuser', 'automation_id', 'step_id', 'start_date', 'end_date'], rows)
    write_json(path / 'automations.json', rows)
    return len(rows)

def snapshot(client, root, kind, start=None, end=None):
    parent = Path(root) / kind / client.subuser
    parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    target = parent / stamp
    with tempfile.TemporaryDirectory(dir=parent, prefix='.partial-') as temp:
        path = Path(temp) / 'snapshot'
        path.mkdir()
        if kind == 'segments':
            count = export_segments(client, path)
        elif kind == 'automations':
            count = export_automations(client, path, start, end)
        elif kind == 'fields':
            fields = client.fields()
            if not isinstance(fields.get('custom_fields'), list) or not isinstance(fields.get('reserved_fields'), list):
                raise ValueError('Unexpected field definition response.')
            write_json(path / 'fields.json', fields)
            count = len(fields['custom_fields']) + len(fields['reserved_fields'])
        else:
            raise ValueError(f'Unknown repository: {kind}')
        write_json(path / 'manifest.json', {'subuser': client.subuser, 'kind': kind, 'exported_at': stamp, 'rows': count,
                                            'start_date': start, 'end_date': end})
        path.rename(target)
    return target, count

def latest_fields(root, subuser):
    parent = Path(root) / 'fields' / subuser
    paths = sorted(parent.glob('*/fields.json'))
    if not paths:
        raise ValueError(f'No cached schema for {subuser}. Run repo fields first.')
    return json.loads(paths[-1].read_text(encoding='utf-8'))
