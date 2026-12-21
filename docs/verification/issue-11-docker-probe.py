"""Isolated four-container #11 live probe; Semantic Scholar is never substituted."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from time import monotonic, sleep
from typing import Any
from urllib.parse import urlencode
from uuid import uuid4

sys.path.insert(0, str(Path.cwd()))
from tests.suplaper.website.daily_utils import identities
from tests.suplaper.website.http_utils import failure, page
from tests.suplaper.website.review_utils import form, submission, values

BASE = runpy.run_path(str(Path.cwd() / 'docs/verification/issue-10-docker-probe.py'))
SERVICES = ('storage', 'collector', 'ml', 'application')
GUARDS = '''
from contextlib import closing
import sqlite3
with closing(sqlite3.connect('/data/overview.sqlite3')) as database, database:
    database.executescript("""
        CREATE TRIGGER final_text BEFORE UPDATE ON texts
        WHEN EXISTS (SELECT 1 FROM analyses WHERE paper_id=OLD.paper_id)
        BEGIN SELECT RAISE(ABORT, 'Successful text was prepared again'); END;
        CREATE TRIGGER final_insert BEFORE INSERT ON texts
        WHEN EXISTS (SELECT 1 FROM analyses WHERE paper_id=NEW.paper_id)
        BEGIN SELECT RAISE(ABORT, 'Successful text was inserted again'); END;
        CREATE TRIGGER final_analysis BEFORE INSERT ON analyses
        WHEN EXISTS (SELECT 1 FROM analyses WHERE paper_id=NEW.paper_id)
        BEGIN SELECT RAISE(ABORT, 'Successful analysis was repeated'); END;
        CREATE TRIGGER final_result BEFORE UPDATE ON analyses
        BEGIN SELECT RAISE(ABORT, 'Successful analysis was updated'); END;
    """)
'''


def command(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(args, text=True, capture_output=True, check=False)
    with (directory / 'commands.log').open('a') as log:
        log.write(f'$ {list(args)!r}\nexit={result.returncode}\n{result.stdout}{result.stderr}\n')
    if check and result.returncode:
        raise RuntimeError(f'{args}: {result.returncode}: {result.stdout}{result.stderr}')
    return result


def compose(*args: str) -> subprocess.CompletedProcess[str]:
    return command('docker', 'compose', '--progress', 'plain', '-p', project,
                   '-f', str(Path.cwd() / 'compose.services.yaml'), '-f', str(directory / 'override.yaml'), *args)


def execute(service: str, script: str) -> str:
    return command('docker', 'exec', project + '-' + service + '-1', 'python', '-c', script).stdout


def record(name: str, value: Any) -> None:
    report[name] = value
    (directory / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(name + ': ' + json.dumps(value, ensure_ascii=False), flush=True)


def state() -> dict[str, Any]:
    return json.loads(execute('storage', BASE['SNAPSHOT']))


def sql(content: str) -> None:
    _ = execute('storage', "from contextlib import closing; import sqlite3\nwith closing(sqlite3.connect('/data/overview.sqlite3')) as database, database:\n    database.executescript(" + repr(content) + ")")


def documents() -> dict[str, Any]:
    return json.loads(execute('collector', BASE['DOCUMENTS']))


def inspection(service: str) -> dict[str, Any]:
    # Config.Env may include proxy credentials or an API key: never record it.
    template = '''{"id":{{json .Id}},"health":{{json .State.Health.Status}},"running":{{json .State.Running}},
"restarts":{{json .RestartCount}},"mounts":{{json .Mounts}},"ports":{{json .NetworkSettings.Ports}}}'''
    return json.loads(command('docker', 'inspect', '--format', template, project + '-' + service + '-1').stdout)


def healthy() -> dict[str, Any]:
    deadline = monotonic() + 180
    while monotonic() < deadline:
        items = {service: inspection(service) for service in SERVICES}
        if all(item['running'] and item['health'] == 'healthy' for item in items.values()):
            if '<table>' not in page(address):
                raise RuntimeError('Healthy GUI did not serve its overview')
            return items
        sleep(1)
    raise RuntimeError('The four containers did not become healthy')


def cycle() -> None:
    _ = submission(address, '/cycle', {})


def verify() -> None:
    # Fail the initial collection with a genuinely stopped Collector, before any source request.
    _ = compose('up', '-d', '--no-build', '--wait', 'storage', 'collector', 'ml')
    _ = execute('storage', GUARDS)
    _ = compose('stop', 'collector')
    _ = compose('up', '-d', '--no-build', '--no-deps', 'application')
    deadline = monotonic() + 60
    while monotonic() < deadline:
        log = command('docker', 'logs', project + '-application-1').stderr
        if 'Background work failed:' in log:
            break
        sleep(1)
    else:
        raise RuntimeError('The initial Collector outage was not reported')
    reason = failure(address)
    failed = state()
    assert failed['boundary'] == [] and failed['counts']['papers'] == 0 and 'collector' in reason, 'Collector outage became a successful empty collection'
    record('initial_collector_outage', {'reason': reason, 'state': failed})
    _ = compose('start', 'collector')
    deadline = monotonic() + 900
    while monotonic() < deadline:
        log = command('docker', 'logs', project + '-application-1').stderr
        if 'Semantic Scholar HTTP' in log:
            raise RuntimeError(log)
        initial = state()
        if initial['boundary'] and initial['schedule']:
            break
        sleep(2)
    else:
        raise RuntimeError('Real initial collection and automatic daily slot did not complete')
    record('initial', initial)
    published = identities(page(address))
    assert published and initial['counts']['papers'] > len(published), 'The real source did not leave a pending article for outage recovery'
    assert initial['counts']['failures'] == 0 and all(form(address, identity) == values('') for identity in published), 'Initial remote analysis failed or was not blank'

    # This additional request really obtains current source metadata, not a local cache.
    identity = published[0]
    metadata = json.loads(execute('application', "import json; from urllib.request import urlopen\nwith urlopen('http://collector:8002/papers/" + identity + "', timeout=300) as response:\n    print(response.read().decode())"))
    source = json.loads(metadata['metadata'])
    assert source['paperId'] == identity and source['title'], 'Collector did not obtain real article metadata'
    record('source_metadata', {'paperId': identity, 'title': source['title']})

    _ = compose('stop', 'collector')
    cycle()
    failed = state()
    assert failed['analyses'] == initial['analyses'] and failed['texts'] == initial['texts'] and failed['counts']['failures'] > 0, 'Collector outage silently prepared text or changed successful results'
    record('preparation_outage', failed)
    _ = compose('start', 'collector')
    _ = compose('stop', 'ml')
    _ = healthy_except('ml')
    cycle()
    unavailable = state()
    assert unavailable['analyses'] == initial['analyses'] and unavailable['counts']['failures'] > failed['counts']['failures'], 'ML outage became success or lost its failure'
    record('ml_outage', unavailable)
    _ = compose('start', 'ml')
    record('recovered_runtime', healthy())
    sql("CREATE TRIGGER reject_publish BEFORE INSERT ON rows WHEN NOT EXISTS (SELECT 1 FROM rows WHERE paper_id=NEW.paper_id) BEGIN SELECT RAISE(ABORT, 'Publication unavailable'); END;")
    for _ in range(initial['counts']['papers']):
        cycle()
        ready = state()
        if ready['counts']['analyses'] == ready['counts']['papers']:
            break
    else:
        raise RuntimeError('Pending real articles did not recover through remote Collector and ML')
    assert ready['counts']['rows'] == initial['counts']['rows'], 'Failed publication created a row'
    assert all(ready['texts'][key] == value for key, value in initial['texts'].items()), 'Recovery recalculated successful text'
    record('publication_outage', ready)
    sql('DROP TRIGGER reject_publish;')
    _ = compose('stop', 'collector', 'ml')
    cycle()
    recovered = state()
    assert recovered['analyses'] == ready['analyses'] and recovered['texts'] == ready['texts'] and recovered['counts']['rows'] == recovered['counts']['papers'] and recovered['counts']['failures'] == ready['counts']['failures'], 'Publication recovery depended on remote text/ML or recomputed a final result'
    record('publication_without_collector_or_ml', recovered)
    _ = compose('start', 'collector', 'ml')
    _ = healthy()
    pdfs = documents()
    assert any(item['characters'] and item['text'] == recovered['texts'].get(key) for key, item in pdfs['pdfs'].items()), 'A complete real PDF did not reach Storage through Collector'
    assert any(item['abstract_fallback'] for item in recovered['sources'].values()), 'Real abstract fallback was absent'
    record('documents', pdfs)
    published = identities(page(address))
    assert len(published) >= 2 and all(form(address, identity) == values('') for identity in published), 'Recovered rows or blank fields were absent'
    expected = {name: name + ': Four services <>&"\n+%' for name in values('')}
    _ = submission(address, '/save?' + urlencode({'paperId': published[-1]}), expected)
    _ = submission(address, '/delete?' + urlencode({'paperId': published[0]}), {})
    frozen = state()
    assert all(frozen['tables'][name] == digest for name, digest in recovered['tables'].items() if name not in {'rows', 'deletions'}), 'Manual actions changed source data or analysis'
    record('edited_deleted', frozen)
    for service in ('collector', 'ml', 'storage'):
        original = healthy()
        _ = execute(service, 'import os,signal; os.kill(1, signal.SIGTERM)')
        sleep(2)
        restarted = healthy()
        assert restarted[service]['id'] == original[service]['id'] and restarted[service]['restarts'] > original[service]['restarts'], 'Service PID1 exit did not trigger its restart policy'
        assert restarted['application']['id'] == original['application']['id'] and restarted['application']['restarts'] == original['application']['restarts'], 'Service restart restarted the application'
        record(service + '_pid1_restart', restarted)
    for service in SERVICES:
        _ = compose('up', '-d', '--no-build', '--no-deps', '--force-recreate', '--wait', '--wait-timeout', '180', service)
        record(service + '_recreated', healthy())
        cycle()
        assert state()['tables'] == frozen['tables'] and documents() == pdfs, 'Recreation or repeat cycle changed final data, failures, slots or PDF files'
        assert form(address, published[-1]) == expected and identities(page(address)) == published[1:], 'Recreation lost edits or resurrected a deleted row'
    _ = compose('stop')
    _ = compose('start')
    record('stop_start', healthy())
    final = state()
    assert final['tables'] == frozen['tables'] and documents() == pdfs, 'Stop/start lost durable data'
    assert final['integrity'] == 'ok' and final['foreign_keys'] == [] and final['journal'] == 'wal', 'SQLite integrity, foreign keys or WAL failed'
    topology = [json.loads(line) for line in compose('ps', '--format', 'json').stdout.splitlines()]
    assert sorted(item['Service'] for item in topology) == sorted(SERVICES), 'Compose did not run exactly the four required services'
    runtime = healthy()
    mounts = [{item['Source'] for item in runtime[name]['mounts']} for name in SERVICES]
    assert all(not first & second for index, first in enumerate(mounts) for second in mounts[index + 1:]), 'Services shared their persistent volumes'
    assert all(not any(runtime[name]['ports'].values()) for name in ('storage', 'collector', 'ml')), 'An internal service exposed a host port'
    isolated = json.loads(execute('application', "import json; from pathlib import Path; print(json.dumps({'sqlite_absent': not Path('/data/overview.sqlite3').exists(), 'pdf_absent': not Path('/data/overview.pdfs').exists()}))"))
    assert all(isolated.values()) and pdfs['sqlite_absent'], 'SQLite or PDF ownership leaked between services'
    record('isolation', isolated)
    record('topology', topology)
    record('final', final)
    record('result', 'PASS')


def healthy_except(stopped: str) -> None:
    deadline = monotonic() + 120
    while monotonic() < deadline:
        if all(inspection(name)['health'] == 'healthy' for name in SERVICES if name != stopped):
            return
        sleep(1)
    raise RuntimeError('Running services did not become healthy')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    _ = parser.add_argument('directory', type=Path)
    _ = parser.add_argument('--port', default='18760')
    _ = parser.add_argument('--proxy', action='store_true')
    _ = parser.add_argument('--pause', default='120')
    _ = parser.add_argument('--query', default='"Leveraging large language models for rare disease named entity recognition" | "Attention Is All You Need for KV Cache in Diffusion LLMs"')
    arguments = parser.parse_args()
    directory = arguments.directory.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    project = 'suplaper-issue11-' + uuid4().hex[:12]
    image = project + ':acceptance'
    address = 'http://127.0.0.1:' + arguments.port
    os.environ.update(SUPLAPER_CONFIG=str(directory / 'config.toml'), SUPLAPER_PORT=arguments.port,
                      SEMANTIC_SCHOLAR_PAUSE=arguments.pause)
    report = {'started': datetime.now(timezone.utc).isoformat(), 'project': project,
              'commit': command('git', 'rev-parse', 'HEAD').stdout.strip()}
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
        '    environment:\n      HTTP_PROXY: ${HTTP_PROXY:-}\n      HTTPS_PROXY: ${HTTPS_PROXY:-}\n      NO_PROXY: localhost,127.0.0.1,storage,collector,ml\n' if arguments.proxy else ''
    ) + ('    command: ["--blank", "--host", "0.0.0.0", "--port", "8003"]\n    volumes: !reset []\n' if name == 'ml' else '') for name in SERVICES))
    try:
        _ = compose('config', '--quiet')
        _ = compose('build')
        verify()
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
        record('cleanup', {'containers': command('docker', 'ps', '-aq', '--filter', 'label=com.docker.compose.project=' + project).stdout.strip(),
                           'volumes': command('docker', 'volume', 'ls', '-q', '--filter', 'label=com.docker.compose.project=' + project).stdout.strip()})
