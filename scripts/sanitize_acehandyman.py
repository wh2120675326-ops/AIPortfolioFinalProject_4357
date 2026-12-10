"""Create a public, inactive reference export; never overwrite the source workflow."""
import argparse
import json
import re
import uuid
from pathlib import Path


def sanitize(source):
    raw = json.loads(Path(source).read_text())
    private_ids = set()
    for node in raw['nodes']:
        doc = node.get('parameters', {}).get('documentId', {})
        if isinstance(doc, dict) and doc.get('value'):
            private_ids.add(str(doc['value']))

    def clean(value):
        if isinstance(value, list):
            return [clean(v) for v in value]
        if isinstance(value, dict):
            return {k: clean(v) for k, v in value.items()
                    if k not in {'credentials', 'webhookId', 'cachedResultUrl', 'cachedResultName'}
                    and not re.search(r'api.?key|access.?token|refresh.?token|password|secret', k, re.I)}
        if isinstance(value, str):
            for private_id in private_ids:
                value = value.replace(private_id, 'REPLACE_WITH_SPREADSHEET_ID')
            value = re.sub(r'https?://[^\s\"<>]+', 'REDACTED_PRIVATE_URL', value)
            value = re.sub(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', 'demo@example.invalid', value)
            value = re.sub(r'\bsk-[A-Za-z0-9_-]+', 'REDACTED_API_KEY', value)
            return value
        return value

    nodes = []
    for n in raw['nodes']:
        node = clean({k: n[k] for k in ['name', 'type', 'typeVersion', 'position', 'parameters']})
        node['id'] = str(uuid.uuid5(uuid.NAMESPACE_URL, 'acehandyman-public/' + n['name']))
        for field in ['documentId', 'sheetName']:
            if field in node['parameters']:
                original = n['parameters'][field]
                label = original.get('cachedResultName', '') if isinstance(original, dict) else ''
                node['parameters'][field] = {
                    '__rl': True, 'mode': 'id' if field == 'documentId' else 'name',
                    'value': 'REPLACE_WITH_SPREADSHEET_ID' if field == 'documentId' else label,
                }
        # Parser examples describe shape only; replace personal sample fields.
        if 'jsonSchemaExample' in node['parameters']:
            example = json.loads(node['parameters']['jsonSchemaExample'])
            for key, val in {'customer_name': 'Demo Customer', 'phone': '000-000-0000',
                             'service_address': 'DEMO ADDRESS', 'email': 'demo@example.invalid',
                             'email_to': 'demo@example.invalid'}.items():
                if key in example:
                    example[key] = val
            node['parameters']['jsonSchemaExample'] = json.dumps(example, indent=2)
        nodes.append(node)
    return {'name': 'AceHandyMan — Sanitized Reference', 'nodes': nodes,
            'connections': raw['connections'], 'active': False,
            'settings': {'executionOrder': raw.get('settings', {}).get('executionOrder', 'v1')},
            'pinData': {}, 'tags': []}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error('Source and output must differ.')
    args.output.write_text(json.dumps(sanitize(args.source), indent=2, ensure_ascii=False) + '\n')
