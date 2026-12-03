"""Bounded natural language parser; every phrase must match in full."""
import re

def parse_text(text, rules):
    text = re.sub(r'\s+', ' ', text.strip().lower()).rstrip('.')
    text = re.sub(r'^(?:generate (?:a )?segment of |customers who |contacts who )', '', text)
    text = re.sub(r'^(?:customers|contacts) who ', '', text)
    parts = re.split(r'\s+and\s+|\s*[,;]\s*', text)
    conditions, policies = [], []
    for part in parts:
        part = part.strip()
        if part in rules['policy_phrases']:
            policies.append(rules['policy_phrases'][part])
            continue
        for rule in rules['phrases']:
            match = re.fullmatch(rule['pattern'], part)
            if match:
                condition = {'field': rule['field'], 'op': rule['op']}
                if 'value' in rule:
                    condition['value'] = rule['value']
                elif match.lastindex:
                    value = match.group(1)
                    condition['value'] = float(value) if '.' in value else int(value)
                conditions.append(condition)
                break
        else:
            raise ValueError(f'Unsupported or ambiguous phrase: {part!r}. Use a JSON intent or a SQL file.')
    if not conditions:
        raise ValueError('Specify at least one audience condition.')
    return {'where': {'and': conditions}, 'policies': policies}