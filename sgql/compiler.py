"""Small allowlisted contact SQL compiler. Advanced event SQL stays in files."""
import math
import re
from datetime import datetime

IDENTIFIER = re.compile(r'[A-Za-z_][A-Za-z0-9_]*\Z')
OPERATORS = {'eq': '=', 'ne': '!=', 'gt': '>', 'gte': '>=', 'lt': '<', 'lte': '<='}
BASE_FIELDS = {'created_at': 'date', 'updated_at': 'date', 'email': 'text', 'contact_id': 'text'}


def field_schema(data):
    fields = dict(BASE_FIELDS)
    for field in data.get('custom_fields', []) + data.get('reserved_fields', []):
        name, kind = field.get('name'), str(field.get('field_type', '')).lower()
        if isinstance(name, str) and IDENTIFIER.fullmatch(name) and kind in {'text', 'number', 'date'}:
            fields[name] = kind
    return {name.casefold(): (name, kind) for name, kind in fields.items()}


def literal(value, kind):
    if kind == 'number':
        if type(value) not in (int, float) or (isinstance(value, float) and not math.isfinite(value)):
            raise ValueError('Expected a finite JSON number.')
        return str(value)
    if not isinstance(value, str) or not value or any(ord(ch) < 32 for ch in value) or '\\' in value:
        raise ValueError('Expected nonempty text without control characters or backslashes.')
    if kind == 'date':
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if dt.tzinfo is None or 'T' not in value:
            raise ValueError('Use an RFC3339 timestamp with timezone for date comparisons.')
    return "'" + value.replace("'", "''") + "'"


def expression(node, schema, depth=0):
    if depth > 12 or not isinstance(node, dict):
        raise ValueError('Invalid or excessively nested condition.')
    for group in ('and', 'or'):
        if group in node:
            children = node[group]
            if set(node) != {group} or not isinstance(children, list) or not children:
                raise ValueError(f'{group} requires a nonempty condition list.')
            return '(' + f' {group.upper()} '.join(expression(x, schema, depth+1) for x in children) + ')'
    if set(node) - {'field', 'op', 'value'} or not isinstance(node.get('field'), str):
        raise ValueError('Expected field, op, and optional value.')
    field = schema.get(node['field'].casefold())
    if not field:
        raise ValueError(f"Unknown or unsupported field: {node['field']}")
    name, kind = field
    op, value = node.get('op'), node.get('value')
    col = f'c.{name}'
    if op in ('is_null', 'is_not_null'):
        if 'value' in node:
            raise ValueError('Null operators do not take a value.')
        return f"{col} IS {'NOT ' if op == 'is_not_null' else ''}NULL"
    if op in ('within_days', 'older_than_days'):
        if kind != 'date' or type(value) is not int or not 1 <= value <= 36500:
            raise ValueError('Relative date operators require a date field and integer days (1–36500).')
        cutoff = f'TIMESTAMPADD(DAY, -{value}, CURRENT_TIMESTAMP())'
        if op == 'within_days':
            return f'({col} >= {cutoff} AND {col} <= CURRENT_TIMESTAMP())'
        return f'{col} < {cutoff}'
    if op not in OPERATORS:
        raise ValueError(f'Unsupported operator: {op}')
    if kind == 'text' and op not in ('eq', 'ne'):
        raise ValueError('Only equality comparisons are supported for text in this compiler.')
    return f'{col} {OPERATORS[op]} {literal(value, kind)}'


def compile_sql(intent, schema, rules):
    if not isinstance(intent, dict) or set(intent) - {'where', 'policies'} or 'where' not in intent:
        raise ValueError('Intent must contain where and optional policies.')
    clauses = [expression(intent['where'], schema)]
    policies = intent.get('policies', [])
    if not isinstance(policies, list) or any(not isinstance(x, str) or x not in rules['policies'] for x in policies):
        raise ValueError('Unknown policy.')
    for policy in dict.fromkeys(policies):
        clauses.append(expression(rules['policies'][policy], schema))
    return 'SELECT c.contact_id, c.updated_at\nFROM contact_data c\nWHERE ' + '\n  AND '.join(clauses) + '\n'
