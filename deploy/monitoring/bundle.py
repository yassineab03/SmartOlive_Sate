"""Package only public monitoring config; never include credentials or runtime files."""
import hashlib
import io
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[2]


def build(source, output):
    files = {}
    for directory in ('prometheus', 'grafana/provisioning', 'grafana/dashboards'):
        for path in sorted((source / directory).rglob('*')):
            if path.is_symlink():
                raise ValueError('Symlinks are forbidden in monitoring configuration')
            if path.is_file():
                files[path.relative_to(source).as_posix()] = path.read_bytes()
    if not files or any(Path(n).suffix not in ('.json', '.yml', '.yaml') for n in files):
        raise ValueError('Unexpected monitoring configuration files')
    for name, body in files.items():
        if name.endswith('.json'):
            json.loads(body)
    hashes = {n: hashlib.sha256(b).hexdigest() for n, b in sorted(files.items())}
    digest = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    files['bundle-manifest.json'] = json.dumps(hashes, sort_keys=True).encode()
    output.mkdir(parents=True, exist_ok=True)
    with tarfile.open(output / 'config.tar', 'w') as archive:
        for name, data in sorted(files.items()):
            entry = tarfile.TarInfo(name)
            entry.mode, entry.size = 0o644, len(data)
            archive.addfile(entry, io.BytesIO(data))
    (output / 'config.env').write_text(
        'OLIVESMART_MONITORING_CONFIG_VOLUME=olivesmart_monitoring_config_' + digest[:16] + '\n'
        'OLIVESMART_MONITORING_CONFIG_SHA=' + digest + '\n')
    return digest


if __name__ == '__main__':
    build(ROOT / 'infra/monitoring', ROOT / '.runtime/monitoring-deploy')
    print('PASS: public monitoring bundle prepared; no credentials included.')
