"""Post-collection Docker regression using saved real metadata; NOT a live search test."""

import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess
import sys
from time import monotonic, sleep
from typing import Any
from uuid import uuid4

sys.path.insert(0, str(Path.cwd()))
from tests.suplaper.website.daily_utils import identities
from tests.suplaper.website.http_utils import page
from tests.suplaper.website.review_utils import form, submission, values

BASE = runpy.run_path(str(Path.cwd() / 'docs/verification/issue-10-docker-probe.py'))
SERVICES = ('storage', 'collector', 'ml', 'application')


def command(*args: str, check: bool = True) -> str:
    result = subprocess.run(args, text=True, capture_output=True, check=False)
    with (directory / 'commands.log').open('a') as log:
        log.write(f'$ {list(args)!r}\nexit={result.returncode}\n{result.stdout}{result.stderr}\n')
    if check and result.returncode:
        raise RuntimeError(f'{args}: {result.returncode}: {result.stdout}{result.stderr}')
    return result.stdout


def compose(*args: str) -> str:
    return command('docker', 'compose', '--progress', 'plain', '-p', project, '-f',
                   str(Path.cwd() / 'compose.services.yaml'), '-f', str(directory / 'override.yaml'), *args)


def execute(service: str, script: str) -> str:
    return command('docker', 'exec', project + '-' + service + '-1', 'python', '-c', script)


def record(name: str, value: Any) -> None:
    report[name] = value
    (directory / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(name + ': ' + json.dumps(value, ensure_ascii=False), flush=True)


def state() -> dict[str, Any]:
    return json.loads(execute('storage', BASE['SNAPSHOT']))


def inspection(service: str) -> dict[str, Any]:
    template = '''{"id":{{json .Id}},"health":{{json .State.Health.Status}},"restarts":{{json .RestartCount}},
"mounts":{{json .Mounts}},"ports":{{json .NetworkSettings.Ports}}}'''
    return json.loads(command('docker', 'inspect', '--format', template, project + '-' + service + '-1'))


def healthy() -> dict[str, Any]:
    deadline = monotonic() + 180
    while monotonic() < deadline:
        runtime = {name: inspection(name) for name in SERVICES}
        if all(item['health'] == 'healthy' for item in runtime.values()) and '<table>' in page(address):
            return runtime
        sleep(1)
    raise RuntimeError('Four saved-data services did not become healthy')


def cycle() -> None:
    _ = submission(address, '/cycle', {})


def verify(snapshot: Path) -> None:
    # Read only papers/collection from an earlier genuine live run, never its results or rows.
    with closing(sqlite3.connect(snapshot.resolve().as_uri() + '?mode=ro', uri=True)) as database:
        papers = [row[0] for row in database.execute('SELECT metadata FROM papers')]
        boundary = database.execute('SELECT completed FROM collection').fetchone()[0]
    if len(papers) < 2:
        raise RuntimeError('Saved source data does not contain two articles')
    record('input', {'snapshot': str(snapshot), 'papers': len(papers), 'boundary': boundary, 'live_search': False})
    _ = compose('up', '-d', '--no-build', '--wait', 'storage', 'collector', 'ml')
    guards = runpy.run_path(str(Path.cwd() / 'docs/verification/issue-11-docker-probe.py'))['GUARDS']
    _ = execute('storage', guards)
    payload = json.dumps({'papers': papers, 'boundary': boundary}, ensure_ascii=False)
    _ = execute('collector', "from urllib.request import Request,urlopen\nwith urlopen(Request('http://storage:8001/collection', data=" + repr(payload.encode()) + ", method='PUT', headers={'Content-Type':'application/json'})) as response:\n    print(response.read().decode())")
    _ = compose('up', '-d', '--no-build', 'application')
    _ = healthy()
    deadline = monotonic() + 180
    while monotonic() < deadline:
        initial = state()
        if initial['schedule']:
            break
        sleep(1)
    else:
        raise RuntimeError('Saved-data daily processing did not finish')
    assert initial['counts']['analyses'] == 1 and initial['counts']['failures'] == 0, 'Saved-data daily quota or preparation failed'
    record('initial', initial)
    _ = compose('stop', 'collector')
    cycle()
    failed = state()
    assert failed['analyses'] == initial['analyses'] and failed['texts'] == initial['texts'] and failed['counts']['failures'] == 1, 'Collector outage became success or recalculated a successful result'
    record('collector_outage', failed)
    _ = compose('start', 'collector')
    _ = compose('stop', 'ml')
    cycle()
    failed = state()
    assert failed['analyses'] == initial['analyses'] and failed['counts']['failures'] == 2, 'ML outage became success or lost its error'
    record('ml_outage', failed)
    _ = compose('start', 'ml')
    cycle()
    recovered = state()
    assert recovered['counts']['analyses'] == len(papers) and recovered['counts']['rows'] == len(papers) and recovered['counts']['failures'] == 2, 'Stopped remote components did not recover'
    assert all(recovered['texts'][key] == value for key, value in initial['texts'].items()), 'Recovery recalculated earlier successful text'
    record('recovered', recovered)
    pdfs = json.loads(execute('collector', BASE['DOCUMENTS']))
    assert any(item['characters'] and item['text'] == recovered['texts'].get(key) for key, item in pdfs['pdfs'].items()), 'Complete real PDF text did not reach Storage'
    assert any(item['abstract_fallback'] for item in recovered['sources'].values()), 'Saved source metadata did not exercise abstract fallback'
    record('documents', pdfs)
    published = identities(page(address))
    assert all(form(address, identity) == values('') for identity in published), 'Production remote ML fields were not blank'
    _ = submission(address, '/save?paperId=' + published[-1], values('Saved-data <>&"\n+%'))
    _ = submission(address, '/delete?paperId=' + published[0], {})
    frozen = state()
    _ = compose('stop', 'collector', 'ml')
    cycle()
    assert state()['tables'] == frozen['tables'], 'Successful data required Collector/ML after editing or deletion'
    _ = compose('start', 'collector', 'ml')
    for service in ('collector', 'ml', 'storage'):
        original = healthy()
        _ = execute(service, 'import os,signal; os.kill(1, signal.SIGTERM)')
        sleep(2)
        restarted = healthy()
        assert restarted[service]['id'] == original[service]['id'] and restarted[service]['restarts'] > original[service]['restarts'], 'PID1 restart policy failed'
        assert restarted['application']['id'] == original['application']['id'] and restarted['application']['restarts'] == original['application']['restarts'], 'Remote restart restarted the application'
        record(service + '_pid1_restart', restarted)
    for service in SERVICES:
        _ = compose('up', '-d', '--no-build', '--no-deps', '--force-recreate', '--wait', '--wait-timeout', '180', service)
        record(service + '_recreated', healthy())
        cycle()
        assert state()['tables'] == frozen['tables'] and json.loads(execute('collector', BASE['DOCUMENTS'])) == pdfs, 'Recreation lost final data or reprocessed an article'
        assert form(address, published[-1]) == values('Saved-data <>&"\n+%') and identities(page(address)) == published[1:], 'Recreation lost edits or deletion'
    _ = compose('stop')
    _ = compose('start')
    runtime = healthy()
    final = state()
    assert final['tables'] == frozen['tables'] and final['integrity'] == 'ok' and final['foreign_keys'] == [] and final['journal'] == 'wal', 'Stop/start or SQLite integrity failed'
    assert sorted(item['Service'] for item in map(json.loads, compose('ps', '--format', 'json').splitlines())) == sorted(SERVICES), 'Compose topology was not four containers'
    mounts = [{item['Source'] for item in runtime[name]['mounts']} for name in SERVICES]
    assert all(not first & second for index, first in enumerate(mounts) for second in mounts[index + 1:]), 'Persistent volumes were shared'
    assert all(not any(runtime[name]['ports'].values()) for name in SERVICES[:-1]), 'An internal service exposed a host port'
    assert execute('application', "from pathlib import Path; assert not Path('/data/overview.sqlite3').exists() and not Path('/data/overview.pdfs').exists(); print('isolated')").strip() == 'isolated', 'SQLite/PDF ownership leaked into application'
    record('runtime', runtime)
    record('final', final)
    record('result', 'PASS_SAVED_DATA_ONLY')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    _ = parser.add_argument('directory', type=Path)
    _ = parser.add_argument('snapshot', type=Path, help='Read-only SQLite from a previous real-source acceptance')
    _ = parser.add_argument('--proxy', action='store_true')
    _ = parser.add_argument('--port', default='18760')
    arguments = parser.parse_args()
    directory = arguments.directory.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    project = 'suplaper-issue11-saved-' + uuid4().hex[:12]
    image = project + ':acceptance'
    address = 'http://127.0.0.1:' + arguments.port
    os.environ.update(SUPLAPER_CONFIG=str(directory / 'config.toml'), SUPLAPER_PORT=arguments.port)
    report = {'started': datetime.now(timezone.utc).isoformat(), 'project': project,
              'commit': command('git', 'rev-parse', 'HEAD').strip(), 'live_search': False}
    (directory / 'config.toml').write_text('''queries = ["unused saved-data regression"]
database = "/data/overview.sqlite3"
host = "0.0.0.0"
port = 8000
n = 1
weekly_day = "mon"
weekly_time = "03:00"
daily_time = "04:00"
timezone = "UTC"
''')
    (directory / 'override.yaml').write_text('services:\n' + ''.join('  ' + name + ':\n    image: ' + image + '\n' + (
        '    environment:\n      HTTP_PROXY: ${HTTP_PROXY:-}\n      HTTPS_PROXY: ${HTTPS_PROXY:-}\n      NO_PROXY: localhost,127.0.0.1,storage,collector,ml\n' if arguments.proxy else ''
    ) + ('    command: ["--blank", "--host", "0.0.0.0", "--port", "8003"]\n    volumes: !reset []\n' if name == 'ml' else '') for name in SERVICES))
    try:
        _ = compose('config', '--quiet')
        _ = compose('build')
        verify(arguments.snapshot)
    except BaseException as error:
        record('error', str(error))
        raise
    finally:
        _ = compose('stop')
        for service in SERVICES:
            _ = command('docker', 'logs', '--timestamps', project + '-' + service + '-1', check=False)
            if service != 'ml':
                _ = command('docker', 'cp', project + '-' + service + '-1:/data', str(directory / (service + '-data')), check=False)
        _ = compose('down', '--volumes', '--remove-orphans')
        _ = command('docker', 'image', 'rm', image, check=False)
        record('cleanup', {'containers': command('docker', 'ps', '-aq', '--filter', 'label=com.docker.compose.project=' + project).strip(),
                           'volumes': command('docker', 'volume', 'ls', '-q', '--filter', 'label=com.docker.compose.project=' + project).strip()})
