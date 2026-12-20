"""Isolated two-container #10 acceptance with the real Semantic Scholar source."""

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
from uuid import uuid4
from urllib.parse import urlencode

sys.path.insert(0, str(Path.cwd()))
from tests.suplaper.website.daily_utils import identities
from tests.suplaper.website.http_utils import page
from tests.suplaper.website.review_utils import form, submission, values

SNAPSHOT = r'''
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
with closing(sqlite3.connect('/data/overview.sqlite3')) as database:
    tables = [row[0] for row in database.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    entries = {name: database.execute('SELECT * FROM ' + name + ' ORDER BY rowid').fetchall() for name in tables}
    texts = dict(database.execute('SELECT paper_id, content FROM texts'))
    sources = {identity: {'title': json.loads(metadata).get('title'),
                         'abstract_fallback': bool(abstract) and texts.get(identity) == abstract}
               for identity, metadata, abstract in entries['papers']}
    result = {'tables': {name: hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode()).hexdigest()
                         for name, rows in entries.items()},
              'counts': {name: len(rows) for name, rows in entries.items()},
              'boundary': entries['collection'], 'schedule': entries['schedule'],
              'attempts': entries['daily_attempts'], 'analyses': entries['analyses'],
              'sources': sources,
              'texts': {identity: hashlib.sha256(text.encode()).hexdigest() for identity, text in texts.items()},
              'integrity': database.execute('PRAGMA integrity_check').fetchone()[0],
              'foreign_keys': database.execute('PRAGMA foreign_key_check').fetchall(),
              'journal': database.execute('PRAGMA journal_mode').fetchone()[0]}
print(json.dumps(result, ensure_ascii=False))
'''

DOCUMENTS = r'''
import hashlib
import json
from pathlib import Path
from pypdf import PdfReader
result = {}
for path in sorted(Path('/data/overview.pdfs').glob('*.pdf')):
    with path.open('rb') as stream:
        text = '\n'.join(page.extract_text() for page in PdfReader(stream).pages)
    result[path.stem.removeprefix('paper-')] = {
        'file': hashlib.sha256(path.read_bytes()).hexdigest(),
        'text': hashlib.sha256(text.encode()).hexdigest(), 'characters': len(text)}
print(json.dumps({'pdfs': result, 'sqlite_absent': not Path('/data/overview.sqlite3').exists()}))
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
                   '-f', str(Path.cwd() / 'compose.storage.yaml'), '-f', str(directory / 'override.yaml'), *args)


def execute(service: str, script: str) -> str:
    return command('docker', 'exec', project + '-' + service + '-1', 'python', '-c', script).stdout


def record(name: str, value: Any) -> None:
    report[name] = value
    (directory / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(name + ': ' + json.dumps(value, ensure_ascii=False), flush=True)


def state() -> dict[str, Any]:
    return json.loads(execute('storage', SNAPSHOT))


def documents() -> dict[str, Any]:
    return json.loads(execute('application', DOCUMENTS))


def inspection(service: str) -> dict[str, Any]:
    # Do not inspect Config.Env: proxy settings and API keys can contain credentials.
    template = '''{"id":{{json .Id}},"health":{{json .State.Health.Status}},"running":{{json .State.Running}},
"restarts":{{json .RestartCount}},"mounts":{{json .Mounts}},"ports":{{json .NetworkSettings.Ports}}}'''
    return json.loads(command('docker', 'inspect', '--format', template, project + '-' + service + '-1').stdout)


def healthy() -> dict[str, Any]:
    deadline = monotonic() + 120
    while monotonic() < deadline:
        items = {service: inspection(service) for service in ('storage', 'application')}
        if all(item['running'] and item['health'] == 'healthy' for item in items.values()):
            if '<table>' not in page(address):
                raise RuntimeError('The healthy application did not serve its overview')
            return items
        sleep(1)
    raise RuntimeError('The two containers did not become healthy')


def verify() -> None:
    record('runtime', healthy())
    deadline = monotonic() + 900
    while monotonic() < deadline:
        log = command('docker', 'logs', project + '-application-1').stderr
        if 'Background work failed:' in log:
            raise RuntimeError(log)
        initial = state()
        if initial['boundary'] and initial['schedule']:
            break
        sleep(2)
    else:
        raise RuntimeError('Live initial collection and daily processing did not complete')
    record('initial', initial)
    pdfs = documents()
    record('documents', pdfs)
    published = identities(page(address))
    assert len(published) >= 2, 'The real source did not publish two articles'
    assert initial['counts']['failures'] == 0, 'Live preparation or analysis failed'
    assert all(form(address, identity) == values('') for identity in published), 'Production Blank fields were not empty'
    assert any(item['characters'] and item['text'] == initial['texts'].get(identity)
               for identity, item in pdfs['pdfs'].items()), 'The complete real PDF did not reach remote Storage'
    assert any(source['abstract_fallback'] for source in initial['sources'].values()), 'The real abstract fallback was absent'
    assert pdfs['sqlite_absent'], 'The application opened its own SQLite database'
    guards = runpy.run_path(str(Path.cwd() / 'docs/verification/issue-9-docker-probe.py'))['GUARDS']
    _ = execute('storage', guards)
    expected = {name: name + ': Remote Docker <>&"\n+%' for name in values('')}
    _ = submission(address, '/save?' + urlencode({'paperId': published[-1]}), expected)
    _ = submission(address, '/delete?' + urlencode({'paperId': published[0]}), {})
    frozen = state()
    assert all(frozen['tables'][name] == digest for name, digest in initial['tables'].items()
               if name not in {'rows', 'deletions'}), 'Manual actions changed original data or analysis'
    record('edited_deleted', frozen)
    original = healthy()
    _ = execute('storage', 'import os,signal; os.kill(1, signal.SIGTERM)')
    sleep(2)
    restarted = healthy()
    assert restarted['storage']['id'] == original['storage']['id'], 'A different container replaced Storage during the process restart'
    assert restarted['storage']['restarts'] > original['storage']['restarts'], 'Storage did not restart after PID1 exited'
    assert restarted['application']['id'] == original['application']['id'] and restarted['application']['restarts'] == original['application']['restarts'], 'Restarting Storage restarted the application'
    record('storage_pid1_restart', restarted)
    for service in ('storage', 'application'):
        _ = compose('up', '-d', '--no-build', '--no-deps', '--force-recreate', '--wait', '--wait-timeout', '120', service)
        record(service + '_recreated', healthy())
        _ = submission(address, '/cycle', {})
        assert state()['tables'] == frozen['tables'], 'Recreation or a repeated cycle changed final data, attempted analysis or lost slot states'
        assert documents() == pdfs, 'Recreation changed PDFs or created application SQLite'
        assert form(address, published[-1]) == expected and identities(page(address)) == published[1:], 'Recreation lost edits or resurrected the deleted row'
    _ = compose('stop')
    _ = compose('start')
    record('stop_start', healthy())
    final = state()
    assert final['tables'] == frozen['tables'] and documents() == pdfs, 'Stop/start lost durable data'
    assert final['integrity'] == 'ok' and final['foreign_keys'] == [] and final['journal'] == 'wal', 'SQLite integrity, foreign keys or WAL failed'
    topology = [json.loads(line) for line in compose('ps', '--format', 'json').stdout.splitlines()]
    assert sorted(item['Service'] for item in topology) == ['application', 'storage'], 'Compose did not run exactly the two required services'
    mounts = healthy()
    assert not {item['Source'] for item in mounts['storage']['mounts']} & {item['Source'] for item in mounts['application']['mounts']}, 'The application shared the SQLite volume'
    assert not any(mounts['storage']['ports'].values()), 'Storage exposed a host port'
    record('topology', topology)
    record('final', final)
    record('result', 'PASS')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    _ = parser.add_argument('directory', type=Path)
    _ = parser.add_argument('--port', default='18750')
    _ = parser.add_argument('--proxy', action='store_true')
    _ = parser.add_argument('--pause', default='60', help='Seconds before each real Semantic Scholar request')
    arguments = parser.parse_args()
    directory = arguments.directory.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    project = 'suplaper-issue10-' + uuid4().hex[:12]
    image = project + ':acceptance'
    address = 'http://127.0.0.1:' + arguments.port
    os.environ.update(SUPLAPER_CONFIG=str(directory / 'config.toml'), SUPLAPER_PORT=arguments.port,
                      SEMANTIC_SCHOLAR_PAUSE=arguments.pause)
    report = {'started': datetime.now(timezone.utc).isoformat(), 'project': project,
              'commit': command('git', 'rev-parse', 'HEAD').stdout.strip()}
    (directory / 'config.toml').write_text('''queries = ['"Leveraging large language models for rare disease named entity recognition" | "Attention Is All You Need for KV Cache in Diffusion LLMs"']
database = "/data/overview.sqlite3"
host = "0.0.0.0"
port = 8000
n = 5
weekly_day = "mon"
weekly_time = "03:00"
daily_time = "04:00"
timezone = "UTC"
''')
    (directory / 'override.yaml').write_text('services:\n  storage:\n    image: ' + image + '\n  application:\n    image: ' + image + '\n' + (
        '    environment:\n      HTTP_PROXY: ${HTTP_PROXY:-}\n      HTTPS_PROXY: ${HTTPS_PROXY:-}\n      NO_PROXY: localhost,127.0.0.1,storage\n' if arguments.proxy else ''
    ))
    try:
        _ = compose('config', '--quiet')
        _ = compose('build')
        _ = compose('up', '-d', '--no-build')
        verify()
    except BaseException as error:
        record('error', str(error))
        raise
    finally:
        _ = compose('stop')
        for service in ('storage', 'application'):
            _ = command('docker', 'logs', '--timestamps', project + '-' + service + '-1', check=False)
            _ = command('docker', 'cp', project + '-' + service + '-1:/data', str(directory / (service + '-data')), check=False)
        _ = compose('down', '--volumes', '--remove-orphans')
        _ = command('docker', 'image', 'rm', image, check=False)
        record('cleanup', {'containers': command('docker', 'ps', '-aq', '--filter', 'label=com.docker.compose.project=' + project).stdout.strip(),
                           'volumes': command('docker', 'volume', 'ls', '-q', '--filter', 'label=com.docker.compose.project=' + project).stdout.strip()})
