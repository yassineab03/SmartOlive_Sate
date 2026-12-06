"""Verify that committed data survives container recreation without deleting a volume."""
from pathlib import Path
import secrets
import subprocess

ROOT = Path(__file__).resolve().parents[1]
probe = 'olivesmart_probe_' + secrets.token_hex(8)

def sql(statement):
    command = [
        'docker', 'compose', 'exec', '-T', 'postgres', 'bash', '-c',
        'PGPASSWORD="$AUTH_DB_PASSWORD" psql -X -h 127.0.0.1 -U "$AUTH_DB_USER" '
        '-d "$AUTH_DB" -v ON_ERROR_STOP=1 -qAt -c "$1"',
        'persistence-check', statement,
    ]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True)
    return result.stdout.strip()

try:
    sql(f'CREATE TABLE public.{probe} (value integer); INSERT INTO public.{probe} VALUES (42);')
    subprocess.run([
        'docker', 'compose', 'up', '-d', '--force-recreate', '--wait',
        '--wait-timeout', '180', 'postgres',
    ], cwd=ROOT, check=True)
    assert sql(f'SELECT value FROM public.{probe}') == '42', 'Stored data did not survive recreation'
    print('OK: committed data survived container recreation using the persistent volume.')
finally:
    sql(f'DROP TABLE IF EXISTS public.{probe}')
