"""Validate analysis OpenAPI references and clearly synthetic examples offline."""
from pathlib import Path
import json
import yaml
from jsonschema import Draft202012Validator, FormatChecker

root=Path(__file__).resolve().parents[1]
spec=yaml.safe_load((root/'openapi.yaml').read_text(encoding='utf-8'))
assert spec['openapi']=='3.1.0'
def refs(node):
    if isinstance(node,dict):
        if '$ref' in node:
            assert node['$ref'].startswith('#/')
            target=spec
            for key in node['$ref'][2:].split('/'):target=target[key]
        for value in node.values():refs(value)
    elif isinstance(node,list):
        for value in node:refs(value)
refs(spec)
for schema in spec['components']['schemas'].values():Draft202012Validator.check_schema(schema)
for name,kind in [('request','CreateForecast'),('response','Forecast'),('page','ForecastPage')]:
    example=json.loads((root/f'examples/{name}.json').read_text(encoding='utf-8'))
    schema=dict(spec['components']['schemas'][kind],components=spec['components'])
    Draft202012Validator(schema,format_checker=FormatChecker()).validate(example)
print('OK: analysis OpenAPI 3.1 schemas, references and synthetic examples.')
