"""Five-container HTTP acceptance. --saved is explicitly NOT a fresh source test."""

import argparse
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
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
from tests.suplaper.website.http_utils import failure, page
from tests.suplaper.website.review_utils import form, status, submission, values

BASE = runpy.run_path('docs/verification/issue-10-docker-probe.py')
GUARDS = runpy.run_path('docs/verification/issue-11-docker-probe.py')['GUARDS']
SERVICES = ('storage', 'collector', 'ml', 'gui', 'webmaster')


def command(*args: str, check: bool = True) -> str:
    result = subprocess.run(args, text=True, capture_output=True, check=False)
    with (directory / 'commands.log').open('a') as log:
        log.write(f'$ {list(args)!r}\nexit={result.returncode}\n{result.stdout}{result.stderr}\n')
    if check and result.returncode:
        raise RuntimeError(f'{args}: {result.returncode}: {result.stdout}{result.stderr}')
    return result.stdout


def compose(*args: str) -> str:
    return command('bash', 'services.sh', '-p', project, '-f', str(directory / 'override.yaml'), *args)


def execute(service: str, script: str) -> str:
    return command('docker', 'exec', project + '-' + service + '-1', 'python', '-c', script)


def record(name: str, value: Any) -> None:
    report[name] = value
    (directory / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(name + ': ' + json.dumps(value, ensure_ascii=False), flush=True)


def state() -> dict[str, Any]:
    return json.loads(execute('storage', BASE['SNAPSHOT']))


def inspection(service: str) -> dict[str, Any]:
    # Never inspect Config.Env: it can contain credentials.
    template = '''{"id":{{json .Id}},"health":{{json .State.Health.Status}},"running":{{json .State.Running}},
"restarts":{{json .RestartCount}},"mounts":{{json .Mounts}},"ports":{{json .NetworkSettings.Ports}}}'''
    return json.loads(command('docker', 'inspect', '--format', template, project + '-' + service + '-1'))


def healthy() -> dict[str, Any]:
    deadline = monotonic() + 180
    while monotonic() < deadline:
        runtime = {name: inspection(name) for name in SERVICES}
        if all(item['running'] and item['health'] == 'healthy' for item in runtime.values()) and '<table>' in page(address):
            return runtime
        sleep(1)
    raise RuntimeError('The five containers did not become healthy')


def start(*services: str) -> None:
    _ = compose('start', *services)
    deadline = monotonic() + 180
    while monotonic() < deadline:
        if all(inspection(name)['health'] == 'healthy' for name in services):
            return
        sleep(1)
    raise RuntimeError(f'Restarted services did not become healthy: {services}')


def request(service: str, url: str, *, data: bytes = b'', method: str = 'POST') -> dict[str, Any]:
    return json.loads(execute(service, '''import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError
try:
    response = urlopen(Request(''' + repr(url) + ', data=' + repr(data) + ', method=' + repr(method) + ''', headers={'Content-Type':'application/json'}), timeout=900)
except HTTPError as error:
    response = error
with response:
    print(json.dumps({'status': response.code, 'body': response.read().decode()}))
'''))


def cycle() -> None:
    _ = submission(address, '/cycle', {})


def initial() -> None:
    _ = compose('up', '-d', '--no-build', '--wait', 'storage', 'collector', 'ml', 'gui')
    _ = execute('storage', GUARDS)
    if arguments.saved:
        with closing(sqlite3.connect(arguments.saved.resolve().as_uri() + '?mode=ro', uri=True)) as database:
            papers = [row[0] for row in database.execute('SELECT metadata FROM papers')]
        # A fresh collection boundary prevents accidentally searching with old saved data.
        payload = json.dumps({'papers': papers, 'boundary': datetime.now(timezone.utc).isoformat()}).encode()
        outcome = request('collector', 'http://storage:8001/collection', data=payload, method='PUT')
        assert outcome['status'] == 200 and len(papers) >= 2, 'Saved metadata was not loaded into fresh Storage'
        record('saved_metadata_only', {'snapshot': str(arguments.saved), 'papers': len(papers), 'live_search': False})
        _ = compose('up', '-d', '--no-build', 'webmaster')
    else:
        _ = compose('stop', 'collector')
        _ = compose('up', '-d', '--no-build', '--no-deps', 'webmaster')
        deadline = monotonic() + 60
        while monotonic() < deadline:
            result = subprocess.run(['docker', 'logs', project + '-webmaster-1'], capture_output=True, text=True, check=True)
            if 'Background work failed:' in result.stderr:
                break
            sleep(1)
        else:
            raise RuntimeError('Stopped Collector was not reported by the background coordinator')
        reason = failure(address)
        failed = state()
        record('initial_collector_outage', {'reason': reason, 'state': failed})
        assert failed['boundary'] == [] and failed['counts']['papers'] == 0 and 'collector' in reason, 'Collector outage became successful initial collection'
        start('collector')
    deadline = monotonic() + 900
    while monotonic() < deadline:
        # Docker logs writes stderr separately; inspect both streams through a bounded command.
        result = subprocess.run(['docker', 'logs', project + '-webmaster-1'], capture_output=True, text=True, check=True)
        if 'Semantic Scholar HTTP' in result.stderr:
            record('source_error', result.stderr)
            raise RuntimeError(result.stderr)
        snapshot = state()
        if snapshot['boundary'] and snapshot['schedule']:
            record('initial', snapshot)
            return
        sleep(2)
    raise RuntimeError('Initial collection and automatic daily slot did not finish')


def controls() -> None:
    before = state()
    published = identities(page(address))
    assert len(published) == 1 and before['counts']['papers'] > 1 and before['counts']['failures'] == 0, 'Initial quota or real metadata did not leave a pending article'
    assert form(address, published[0]) == values(''), 'Remote Blank did not publish empty fields'
    record('runtime', healthy())
    for service in ('collector', 'ml'):
        _ = compose('stop', service)
        cycle()
        failed = state()
        assert failed['analyses'] == before['analyses'] and failed['counts']['failures'] > before['counts']['failures'], 'An unavailable service became success or recomputed a final analysis'
        record(service + '_outage', failed)
        before = failed
        start(service)
    _ = compose('stop', 'gui')
    for _ in range(before['counts']['papers']):
        outcome = request('collector', 'http://webmaster:8000/cycle')
        ready = state()
        if ready['counts']['analyses'] == ready['counts']['papers']:
            break
    else:
        raise RuntimeError('Pending real articles did not finish their analyses during the GUI outage')
    assert outcome['status'] == 200 and ready['counts']['analyses'] == ready['counts']['papers'] and ready['counts']['rows'] == 1 and ready['counts']['failures'] > before['counts']['failures'], 'GUI outage lost final analyses, published behind its back or lost the failure'
    record('gui_publication_outage', ready)
    start('gui')
    _ = compose('stop', 'collector', 'ml')
    cycle()
    recovered = state()
    assert recovered['analyses'] == ready['analyses'] and recovered['texts'] == ready['texts'] and recovered['counts']['rows'] == recovered['counts']['papers'] and recovered['counts']['failures'] == ready['counts']['failures'], 'GUI publication recovery depended on text/ML or repeated analysis'
    record('publication_recovery_without_collector_ml', recovered)
    start('collector', 'ml')
    documents = json.loads(execute('collector', BASE['DOCUMENTS']))
    assert any(item['characters'] and item['text'] == recovered['texts'].get(key) for key, item in documents['pdfs'].items()), 'A complete real PDF did not reach Storage'
    assert any(item['abstract_fallback'] for item in recovered['sources'].values()), 'Real abstract fallback was absent'
    record('documents', documents)
    # The coordinator serves commands only. Its UI routes do not forward to GUI.
    for route in ('/', '/edit?paperId=' + published[0], '/save?paperId=' + published[0], '/delete?paperId=' + published[0]):
        response = request('gui', 'http://webmaster:8000' + route, method='GET' if route in ('/', '/edit?paperId=' + published[0]) else 'POST')
        assert response['status'] == 404 and '<table>' not in response['body'], 'Web Master exposed or proxied the browser UI'
    _ = compose('stop', 'webmaster')
    published = identities(page(address))
    expected = {name: name + ': Five services <>&"\n+%' for name in values('')}
    _ = submission(address, '/save?paperId=' + published[-1], expected)
    _ = submission(address, '/delete?paperId=' + published[0], {})
    assert status(address, '/cycle', method='POST', body=b'') == 502 and form(address, published[-1]) == expected, 'GUI edits depended on the stopped Web Master or its command failure was hidden'
    frozen = state()
    assert all(frozen['tables'][name] == digest for name, digest in recovered['tables'].items() if name not in {'rows', 'deletions'}), 'Browser actions changed source data or analyses'
    record('gui_without_webmaster', frozen)
    start('webmaster')
    _ = healthy()
    _ = compose('stop', 'storage')
    assert status(address, '/', method='GET', body=b'') == 502, 'GUI hid a Storage outage'
    start('storage')
    _ = healthy()
    for service in SERVICES:
        original = healthy()
        _ = execute(service, 'import os, signal; os.kill(1, signal.SIGTERM)')
        sleep(2)
        restarted = healthy()
        assert restarted[service]['id'] == original[service]['id'] and restarted[service]['restarts'] > original[service]['restarts'], 'PID1 exit did not trigger restart policy'
        record(service + '_pid1_restart', restarted)
    for service in SERVICES:
        _ = compose('up', '-d', '--no-build', '--no-deps', '--force-recreate', '--wait', '--wait-timeout', '180', service)
        record(service + '_recreated', healthy())
        cycle()
        assert state()['tables'] == frozen['tables'] and json.loads(execute('collector', BASE['DOCUMENTS'])) == documents, 'Recreation or repeat processing changed durable final data'
        assert form(address, published[-1]) == expected and identities(page(address)) == published[1:], 'Recreation lost edits or resurrected a deletion'
    _ = compose('stop')
    _ = compose('start')
    runtime = healthy()
    final = state()
    assert final['tables'] == frozen['tables'] and final['integrity'] == 'ok' and final['foreign_keys'] == [] and final['journal'] == 'wal', 'Stop/start lost data or SQLite integrity failed'
    topology = list(map(json.loads, compose('ps', '--format', 'json').splitlines()))
    assert sorted(item['Service'] for item in topology) == sorted(SERVICES), 'Compose did not run exactly five services'
    mounts = [{item['Source'] for item in runtime[name]['mounts']} for name in SERVICES]
    assert all(not first & second for index, first in enumerate(mounts) for second in mounts[index + 1:]), 'Persistent volumes were shared'
    assert all(not any(runtime[name]['ports'].values()) for name in SERVICES if name != 'gui'), 'An internal service exposed a host port'
    for service in ('gui', 'webmaster', 'ml'):
        assert execute(service, "from pathlib import Path; assert not Path('/data/overview.sqlite3').exists() and not Path('/data/overview.pdfs').exists(); print('isolated')").strip() == 'isolated', 'SQLite/PDF ownership leaked'
    record('topology', topology)
    record('final', final)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    _ = parser.add_argument('directory', type=Path)
    _ = parser.add_argument('--saved', type=Path, help='Read-only earlier live SQLite; does not test a new source search')
    _ = parser.add_argument('--proxy', action='store_true')
    _ = parser.add_argument('--port', default='18762')
    _ = parser.add_argument('--pause', default='180')
    _ = parser.add_argument('--query', default='"rare disease named entity recognition" | "KV Cache in Diffusion LLMs"')
    arguments = parser.parse_args()
    directory = arguments.directory.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    project = 'suplaper-issue12-' + uuid4().hex[:12]
    image = project + ':acceptance'
    address = 'http://127.0.0.1:' + arguments.port
    os.environ.update(SUPLAPER_CONFIG=str(directory / 'config.toml'), SUPLAPER_PORT=arguments.port, SEMANTIC_SCHOLAR_PAUSE=arguments.pause)
    report = {'started': datetime.now(timezone.utc).isoformat(), 'project': project,
              'commit': command('git', 'rev-parse', 'HEAD').strip(), 'live_search': not bool(arguments.saved)}
    record('build_sources', {str(path): sha256(path.read_bytes()).hexdigest() for path in sorted([*Path('src').rglob('*.py'), Path('Dockerfile'), Path('uv.lock'), Path('compose.micro.yaml'), Path('services.sh')])})
    (directory / 'config.toml').write_text('queries = ' + json.dumps([arguments.query]) + '\n' + '''database = "/data/overview.sqlite3"
host = "0.0.0.0"
port = 8000
n = 1
weekly_day = "mon"
weekly_time = "03:00"
daily_time = "04:00"
timezone = "UTC"
''')
    (directory / 'override.yaml').write_text('services:\n' + ''.join('  ' + name + ':\n    image: ' + image + '\n' + (
        '    environment:\n      HTTP_PROXY: ${HTTP_PROXY:-}\n      HTTPS_PROXY: ${HTTPS_PROXY:-}\n      NO_PROXY: localhost,127.0.0.1,storage,collector,ml,gui,webmaster\n' if arguments.proxy else ''
    ) + ('    command: ["--blank", "--host", "0.0.0.0", "--port", "8003"]\n    volumes: !reset []\n' if name == 'ml' else '') for name in SERVICES))
    try:
        _ = compose('config', '--quiet')
        _ = compose('build')
        initial()
        controls()
        # Metadata is a separate live source request; preserve its body on failure.
        if not arguments.saved:
            identity = state()['analyses'][0][0]
            response = request('gui', 'http://collector:8002/papers/' + identity, method='GET')
            record('live_metadata', response)
            assert response['status'] == 200 and json.loads(json.loads(response['body'])['metadata'])['paperId'] == identity, 'Fresh Semantic Scholar metadata GET failed'
        record('result', 'PASS_SAVED_DATA_ONLY' if arguments.saved else 'PASS')
    except BaseException as error:
        record('error', str(error))
        raise
    finally:
        _ = compose('stop')
        for service in SERVICES:
            _ = command('docker', 'logs', '--timestamps', project + '-' + service + '-1', check=False)
            if service in ('storage', 'collector', 'webmaster'):
                _ = command('docker', 'cp', project + '-' + service + '-1:/data', str(directory / (service + '-data')), check=False)
        _ = compose('down', '--volumes', '--remove-orphans')
        _ = command('docker', 'image', 'rm', image, check=False)
        record('cleanup', {'containers': command('docker', 'ps', '-aq', '--filter', 'label=com.docker.compose.project=' + project).strip(),
                           'volumes': command('docker', 'volume', 'ls', '-q', '--filter', 'label=com.docker.compose.project=' + project).strip()})
