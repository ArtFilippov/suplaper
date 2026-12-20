"""Current monolith Compose regression on saved real metadata; no new Scholar search."""

import argparse
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from uuid import uuid4

def command(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(args, text=True, capture_output=True, check=False)
    with (directory / 'commands.log').open('a') as log:
        log.write(f'$ {list(args)!r}\nexit={result.returncode}\n{result.stdout}{result.stderr}\n')
    if check and result.returncode:
        raise RuntimeError(f'{args}: exit {result.returncode}: {result.stdout}{result.stderr}')
    return result


def compose(*args: str) -> subprocess.CompletedProcess[str]:
    return command('docker', 'compose', '--progress', 'plain', '-p', project,
                   '-f', str(Path.cwd() / 'compose.yaml'), '-f', str(directory / 'override.yaml'), *args)


def record(name: str, value: object) -> None:
    report[name] = value
    (directory / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(name + ': ' + json.dumps(value, ensure_ascii=False), flush=True)


parser = argparse.ArgumentParser()
_ = parser.add_argument('directory', type=Path)
_ = parser.add_argument('snapshot', type=Path)
_ = parser.add_argument('--proxy', action='store_true')
arguments = parser.parse_args()
directory = arguments.directory.resolve()
directory.mkdir(parents=True, exist_ok=False)
project = 'suplaper-issue12-monolith-' + uuid4().hex[:12]
image = project + ':acceptance'
os.environ.update(SUPLAPER_CONFIG=str(directory / 'config.toml'), SUPLAPER_PORT='18765')
(directory / 'config.toml').write_text('''queries = ["unused saved-data regression"]
database = "/data/overview.sqlite3"
host = "0.0.0.0"
port = 8000
n = 5
weekly_day = "mon"
weekly_time = "03:00"
daily_time = "04:00"
timezone = "UTC"
''')
(directory / 'override.yaml').write_text('services:\n  monolith:\n    image: ' + image + '\n    command: ["/config/config.toml", "--manual"]\n' + (
    '    environment:\n      HTTP_PROXY: ${HTTP_PROXY:-}\n      HTTPS_PROXY: ${HTTPS_PROXY:-}\n      NO_PROXY: localhost,127.0.0.1\n' if arguments.proxy else ''
))
report: dict[str, object] = {'started': datetime.now(timezone.utc).isoformat(), 'project': project,
                            'live_search': False, 'snapshot': str(arguments.snapshot)}
record('commit', command('git', 'rev-parse', 'HEAD').stdout.strip())
record('build_sources', {str(path): sha256(path.read_bytes()).hexdigest() for path in sorted([*Path('src').rglob('*.py'), Path('Dockerfile'), Path('uv.lock'), Path('compose.yaml')])})
with closing(sqlite3.connect(arguments.snapshot.resolve().as_uri() + '?mode=ro', uri=True)) as database:
    papers = [row[0] for row in database.execute('SELECT metadata FROM papers')]
try:
    _ = compose('config', '--quiet')
    _ = compose('build')
    _ = compose('up', '-d', '--no-build', '--wait', '--wait-timeout', '120')
    payload = json.dumps({'papers': papers, 'boundary': datetime.now(timezone.utc).isoformat()})
    script = '''from contextlib import closing
import json,sqlite3
from suplaper.paper.snapshot import Snapshot
from suplaper.storage.harvest import Harvest
payload = json.loads(''' + repr(payload) + ''')
with closing(sqlite3.connect('/data/overview.sqlite3')) as database:
    Harvest(database).collect([Snapshot(content) for content in payload['papers']], boundary=payload['boundary'])
'''
    _ = command('docker', 'exec', project + '-monolith-1', 'python', '-c', script)
    _ = compose('stop')
    override = directory / 'override.yaml'
    _ = override.write_text(override.read_text().replace(', "--manual"', ''))
    _ = compose('up', '-d', '--no-build', '--force-recreate')
    # The accepted #9 probe owns verification and cleanup through its public CLI.
    result = command(sys.executable, 'docs/verification/issue-9-docker-probe.py', str(directory),
                     '--project', project, '--port', '18765', '--existing', check=False)
    report.update(json.loads((directory / 'report.json').read_text()))
    if result.returncode:
        raise RuntimeError(f'Monolith verification failed: {result.stdout}{result.stderr}')
    (directory / 'retained-data').rename(directory / 'retained-final')
    record('result', 'PASS_MONOLITH_SAVED_DATA_ONLY')
except BaseException as error:
    record('error', str(error))
    raise
finally:
    _ = compose('stop')
    _ = command('docker', 'logs', '--timestamps', project + '-monolith-1', check=False)
    _ = command('docker', 'cp', project + '-monolith-1:/data', str(directory / 'retained-final'), check=False)
    _ = compose('down', '--volumes', '--remove-orphans')
    _ = command('docker', 'image', 'rm', image, check=False)
    record('cleanup', {name: command('docker', *args).stdout.strip() for name, args in {
        'containers': ('ps', '-aq', '--filter', 'label=com.docker.compose.project=' + project),
        'volumes': ('volume', 'ls', '-q', '--filter', 'label=com.docker.compose.project=' + project),
    }.items()})
