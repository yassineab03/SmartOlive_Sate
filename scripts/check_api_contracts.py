"""Validate shared OpenAPI references and examples without scientific datasets."""
from pathlib import Path
import json
import yaml
from jsonschema import Draft202012Validator

root=Path(__file__).resolve().parents[1]
spec=yaml.safe_load((root/'docs/contracts/orchard.openapi.yaml').read_text(encoding='utf-8'))
assert spec['openapi']=='3.1.0'
def refs(node):
    if isinstance(node,dict):
        if '$ref' in node:
            assert node['$ref'].startswith('#/')
            target=spec
            for part in node['$ref'][2:].split('/'):target=target[part]
        for value in node.values():refs(value)
    elif isinstance(node,list):
        for value in node:refs(value)
refs(spec)
for schema in spec['components']['schemas'].values():Draft202012Validator.check_schema(schema)
for name,schema_name in [('parcels','ParcelPage'),('observations','History')]:
    example=json.loads((root/f'docs/contracts/examples/{name}.json').read_text(encoding='utf-8'))
    schema=dict(spec['components']['schemas'][schema_name],components=spec['components'])
    Draft202012Validator(schema).validate(example)
print('OK: OpenAPI 3.1 references, schema definitions and frontend examples.')
