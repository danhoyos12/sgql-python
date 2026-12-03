import argparse
import json
import logging
import sys
from datetime import date, timedelta
from pathlib import Path
import requests
from .client import SendGrid, SendGridError, SUBUSERS
from .compiler import compile_sql, field_schema
from .repository import latest_fields, snapshot
from .text import parse_text

log = logging.getLogger('sgql')


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def parser():
    p = argparse.ArgumentParser(prog='sgql', description='SendGrid segmentation toolkit')
    p.add_argument('--repo-dir', type=Path, default=Path('repositories'))
    p.add_argument('--rules', type=Path, default=Path('config/business_rules.json'))
    sub = p.add_subparsers(dest='command', required=True)
    create = sub.add_parser('create', help='Preview or create a dynamic segment from SQL')
    create.add_argument('--subuser', choices=SUBUSERS, required=True)
    create.add_argument('--name', required=True)
    create.add_argument('--file', type=Path, required=True)
    create.add_argument('--parent-list')
    create.add_argument('--apply', action='store_true', help='Actually create the segment')
    inspect = sub.add_parser('inspect', help='Get query and validation status')
    inspect.add_argument('--subuser', choices=SUBUSERS, required=True)
    inspect.add_argument('--id', required=True)
    repo = sub.add_parser('repo', help='Export a timestamped metadata repository')
    repo.add_argument('kind', choices=['segments', 'automations', 'fields'])
    repo.add_argument('--subuser', choices=(*SUBUSERS, 'all'), required=True)
    repo.add_argument('--start', type=date.fromisoformat, default=date.today()-timedelta(days=365))
    repo.add_argument('--end', type=date.fromisoformat, default=date.today())
    generate = sub.add_parser('generate', help='Compile JSON intent or bounded natural language into SQL')
    generate.add_argument('--subuser', choices=SUBUSERS, required=True)
    source = generate.add_mutually_exclusive_group(required=True)
    source.add_argument('--intent', type=Path)
    source.add_argument('--text')
    generate.add_argument('--schema-file', type=Path, help='Explicit offline schema instead of latest cached subuser schema')
    generate.add_argument('--out', type=Path, help='Write SQL to a new file; never overwrite')
    return p


def run(args):
    ## TODO: Test run and expand text-to-SQL commands
    if args.command == 'generate':
        rules = read_json(args.rules)
        data = read_json(args.schema_file) if args.schema_file else latest_fields(args.repo_dir, args.subuser)
        if args.schema_file:
            log.warning('Using offline schema %s; not verified against %s.', args.schema_file, args.subuser)
        intent = read_json(args.intent) if args.intent else parse_text(args.text, rules)
        sql = compile_sql(intent, field_schema(data), rules)
        log.info('Structured intent: %s', json.dumps(intent))
        print(sql, end='')
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            with args.out.open('x', encoding='utf-8') as f:
                f.write(sql)
            log.info('SQL written to %s', args.out)
        return 0
    if args.command == 'create':
        sql = args.file.read_text(encoding='utf-8-sig').strip()
        if not sql:
            raise ValueError('SQL file is empty.')
        print(f'Subuser: {args.subuser}\nSegment: {args.name}\nParent list: {args.parent_list or "all contacts"}\n\n{sql}\n')
        if not args.apply:
            print('Preview only. Add --apply to submit to SendGrid; SQL has not been validated by SendGrid.')
            return 0
        with SendGrid(args.subuser) as client:
            try:
                result = client.create(args.name, sql, args.parent_list)
            except (requests.ConnectionError, requests.Timeout) as exc:
                raise SendGridError('Create outcome unknown. Inspect SendGrid before retrying.') from exc
        result.pop('contacts_sample', None)
        print(json.dumps(result, indent=2))
        status = (result.get('status') or {}).get('query_validation')
        log.info('Create response received. Validation: %s; inspect later for final count/status.', status or 'unknown')
        return 1 if status == 'INVALID' else 0
    if args.command == 'inspect':
        with SendGrid(args.subuser) as client:
            result = client.segment(args.id)
        result.pop('contacts_sample', None)
        print(json.dumps(result, indent=2))
        return 0
    if args.start > args.end:
        raise ValueError('Start date must be <= end date.')
    accounts = SUBUSERS if args.subuser == 'all' else (args.subuser,)
    failed = []
    for account in accounts:
        try:
            log.info('Exporting %s for %s', args.kind, account)
            with SendGrid(account) as client:
                path, count = snapshot(client, args.repo_dir, args.kind, args.start.isoformat(), args.end.isoformat())
            log.info('Published %s (%d records)', path, count)
        except (ValueError, OSError, requests.RequestException, SendGridError, KeyError, TypeError) as exc:
            log.error('%s: %s', account, exc)
            failed.append(account)
    if failed:
        log.error('Export failed for: %s. Successful subuser snapshots remain available.', ', '.join(failed))
    return int(bool(failed))


def main():
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    args = parser().parse_args()
    try:
        return run(args)
    except (ValueError, OSError, requests.RequestException, SendGridError, KeyError, TypeError) as exc:
        log.error('%s', exc)
        return 1


if __name__ == '__main__':
    sys.exit(main())
