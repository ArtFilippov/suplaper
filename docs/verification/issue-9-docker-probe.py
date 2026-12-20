"""One-off #9 Docker acceptance; run from the repository root with uv."""

import argparse
from base64 import b64encode
from datetime import datetime, timezone
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from time import monotonic, sleep
from typing import Any
from urllib.parse import urlencode
from uuid import uuid4

sys.path.insert(0, str(Path.cwd()))
from tests.suplaper.website.daily_utils import identities
from tests.suplaper.website.http_utils import page
from tests.suplaper.website.review_utils import form, submission, values


SNAPSHOT = r'''
from contextlib import closing
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import sqlite3
import suplaper
from pypdf import PdfReader

path = Path('/data/overview.sqlite3')
with closing(sqlite3.connect(path)) as database:
    tables = [row[0] for row in database.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    entries = {name: database.execute('SELECT * FROM ' + name + ' ORDER BY rowid').fetchall() for name in tables}
    integrity = database.execute('PRAGMA integrity_check').fetchone()[0]
    journal = database.execute('PRAGMA journal_mode').fetchone()[0]
    foreign = database.execute('PRAGMA foreign_key_check').fetchall()
    texts = dict(database.execute('SELECT paper_id, content FROM texts'))
    articles = [(identity, json.loads(metadata), abstract) for identity, metadata, abstract in entries['papers']]
    hashes = {name: hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode()).hexdigest() for name, rows in entries.items()}
    dates = [metadata.get('publicationDate') or str(metadata['year'])+'-01-01' for _, metadata, _ in articles]
    pdfs = {}
    for file in sorted(path.with_suffix('.pdfs').glob('*.pdf')):
        identity = file.stem.removeprefix('paper-')
        with file.open('rb') as stream:
            content = '\n'.join(page.extract_text() for page in PdfReader(stream).pages)
        pdfs[identity] = {'sha256': hashlib.sha256(file.read_bytes()).hexdigest(), 'bytes': file.stat().st_size,
                          'characters': len(content), 'full_text_matches': content == texts.get(identity)}
    result = {
        'counts': {name: len(rows) for name, rows in entries.items()}, 'tables': hashes,
        'integrity': integrity, 'foreign_keys': foreign, 'journal': journal,
        'boundary': entries['collection'], 'schedule': entries['schedule'], 'slots': entries['daily_slots'],
        'attempts': entries['daily_attempts'], 'analyses': entries['analyses'], 'deletions': entries['deletions'],
        'identities': [identity for identity, _, _ in articles],
        'oldest': min(dates, default=''), 'newest': max(dates, default=''),
        'sources': {identity: {'title': metadata.get('title'), 'pdf': metadata.get('openAccessPdf'),
                              'abstract_characters': len(abstract), 'text_characters': len(texts.get(identity, '')),
                              'abstract_fallback': bool(abstract) and texts.get(identity) == abstract}
                    for identity, metadata, abstract in articles},
        'pdfs': pdfs, 'uid': os.getuid(), 'gid': os.getgid(),
        'files': {file.name: {'bytes': file.stat().st_size, 'uid': file.stat().st_uid, 'gid': file.stat().st_gid,
                              'inode': file.stat().st_ino} for file in sorted(path.parent.iterdir())},
        'package': suplaper.__file__,
        'distributions': sorted((item.metadata['Name'], item.version) for item in importlib.metadata.distributions()),
        'source_checkout_absent': not Path('/app/src').exists(),
    }
print(json.dumps(result, ensure_ascii=False, sort_keys=True))
'''

GUARDS = '''
import sqlite3
with sqlite3.connect('/data/overview.sqlite3') as database:
    database.executescript("""
        CREATE TRIGGER final_text BEFORE UPDATE ON texts
        BEGIN SELECT RAISE(ABORT, 'Successful text was prepared again'); END;
        CREATE TRIGGER final_insert BEFORE INSERT ON texts
        WHEN EXISTS (SELECT 1 FROM analyses WHERE paper_id=NEW.paper_id)
        BEGIN SELECT RAISE(ABORT, 'Successful text was inserted again'); END;
        CREATE TRIGGER final_analysis BEFORE INSERT ON analyses
        BEGIN SELECT RAISE(ABORT, 'Successful analysis was repeated'); END;
        CREATE TRIGGER final_result BEFORE UPDATE ON analyses
        BEGIN SELECT RAISE(ABORT, 'Successful analysis was updated'); END;
    """)
print('Four finality guards installed on the isolated acceptance database')
'''


def command(*arguments: str, input: str = '', check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(arguments, input=input, text=True, capture_output=True, check=False)
    with (directory / 'commands.log').open('a') as stream:
        stream.write(f'$ {list(arguments)!r}\nexit={result.returncode}\n{result.stdout}{result.stderr}\n')
    if check and result.returncode:
        raise RuntimeError(f'{arguments}: exit {result.returncode}: {result.stdout}{result.stderr}')
    return result


def compose(*arguments: str, input: str = '') -> subprocess.CompletedProcess[str]:
    return command('docker', 'compose', '--progress', 'plain', '-p', project, '-f', str(Path.cwd() / 'compose.yaml'),
                   '-f', str(directory / 'override.yaml'), *arguments, input=input)


def inspect() -> dict[str, Any]:
    # Never capture Config.Env: a host proxy or an API key can contain credentials.
    template = '''{"id":{{json .Id}},"image":{{json .Image}},"running":{{json .State.Running}},
"health":{{json .State.Health.Status}},"restarts":{{json .RestartCount}},"exit":{{json .State.ExitCode}},
"oom":{{json .State.OOMKilled}},"restart_policy":{{json .HostConfig.RestartPolicy}},
"stop_timeout":{{json .Config.StopTimeout}},"mounts":{{json .Mounts}},
"ports":{{json .NetworkSettings.Ports}},"path":{{json .Path}},"args":{{json .Args}}}'''
    item = json.loads(command('docker', 'inspect', '--format', template, container).stdout)
    item['mounts'] = sorted(
        ({key: mount[key] for key in ('Type', 'Source', 'Destination', 'RW')} for mount in item['mounts']),
        key=lambda mount: mount['Destination']
    )
    return item


def state() -> dict[str, Any]:
    return json.loads(command('docker', 'exec', '-i', container, 'python', '-c', SNAPSHOT).stdout)


def healthy(restarts: int = 0) -> dict[str, Any]:
    deadline = monotonic() + 120
    while monotonic() < deadline:
        item = inspect()
        if item['health'] == 'healthy' and item['running'] and item['restarts'] >= restarts:
            if '<table>' not in page(address):
                raise RuntimeError('The healthy container did not serve its HTML table')
            return item
        sleep(1)
    raise RuntimeError('The container did not recover its health and restart count')


def record(name: str, result: Any) -> None:
    report[name] = result
    (directory / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(name + ': ' + json.dumps(result, ensure_ascii=False), flush=True)


def verify() -> None:
    record('runtime', healthy())
    if arguments.resume:
        prior = json.loads((arguments.resume / 'report.json').read_text())
        initial = state()
        frozen = prior['edited_deleted']
        assert initial['tables'] == frozen['tables'] and initial['pdfs'] == frozen['pdfs'], 'The saved live dataset did not restore unchanged'
        published = prior['initial']['identities']
        expected = {name: name + ': Docker Монолит <>&"\n+%' for name in values('')}
        record('continued_from', str(arguments.resume))
        record('continued_initial', initial)
    else:
        initial, frozen, published, expected = collection()
    lifecycle(initial, frozen, published, expected)


def collection() -> tuple[dict[str, Any], dict[str, Any], list[str], dict[str, str]]:
    deadline = monotonic() + 600
    while monotonic() < deadline:
        diagnostic = command('docker', 'logs', container).stderr
        if 'Background work failed:' in diagnostic:
            raise RuntimeError(diagnostic)
        initial = state()
        if initial['boundary'] and initial['schedule']:
            break
        sleep(3)
    else:
        raise RuntimeError('Automatic initial collection and daily processing did not complete')
    record('initial', initial)
    published = identities(page(address))
    assert len(published) >= 2, 'The live container did not publish two articles'
    assert initial['counts']['failures'] == 0, 'Live preparation or analysis failed'
    assert all(form(address, identity) == values('') for identity in published), 'Production Blank fields were not empty'
    assert any(item['full_text_matches'] and item['characters'] > 0 for item in initial['pdfs'].values()), 'Full PDF text did not reach analysis'
    assert any(item['abstract_fallback'] for item in initial['sources'].values()), 'A real abstract did not reach analysis'
    assert initial['uid'] == initial['gid'] == 10001, 'The image did not use its unprivileged user'
    assert initial['journal'] == 'wal', 'SQLite did not use WAL'
    assert all(name in initial['files'] for name in ['overview.sqlite3-wal', 'overview.sqlite3-shm', 'overview.daily.lock']), 'Durable runtime files were absent'
    assert initial['source_checkout_absent'] and initial['distributions'] == [['pypdf', '6.21.4'], ['suplaper', '0.1.0']], 'The image was not a production-only installation'
    _ = command('docker', 'exec', '-i', container, 'python', '-c', GUARDS)
    expected = {name: name + ': Docker Монолит <>&"\n+%' for name in values('')}
    _ = submission(address, '/save?' + urlencode({'paperId': published[-1]}), expected)
    assert form(address, published[-1]) == expected, 'The GUI did not save all twelve fields'
    _ = submission(address, '/delete?' + urlencode({'paperId': published[0]}), {})
    assert identities(page(address)) == published[1:], 'The GUI did not hide the deleted row'
    frozen = state()
    assert all(frozen['tables'][name] == digest for name, digest in initial['tables'].items() if name not in {'rows', 'deletions'}), 'Manual edits changed original article data or analysis'
    record('edited_deleted', frozen)
    return initial, frozen, published, expected


def lifecycle(initial: dict[str, Any], frozen: dict[str, Any], published: list[str], expected: dict[str, str]) -> None:
    original = inspect()
    _ = compose('up', '-d', '--no-build', '--force-recreate', '--wait', '--wait-timeout', '120')
    recreated = healthy()
    assert recreated['id'] != original['id'] and recreated['image'] == original['image'], 'Compose did not recreate from the same image'
    assert recreated['mounts'] == original['mounts'], 'Compose did not preserve the named volume and read-only configuration'
    record('recreated', recreated)
    assert state()['tables'] == frozen['tables'], 'Recreation changed persistent tables'
    assert state()['pdfs'] == frozen['pdfs'], 'Recreation changed persistent PDFs'
    assert form(address, published[-1]) == expected and identities(page(address)) == published[1:], 'Recreation lost edits or resurrected the deleted row'
    record('post_recreate', state())
    _ = submission(address, '/cycle', {})
    assert state()['tables'] == frozen['tables'], 'A repeat cycle changed final data or attempted successful analysis again'
    record('repeat_cycle', {'http': 303, 'unchanged': True, 'visible': identities(page(address)), 'fields': len(expected)})
    before = inspect()
    assert before['restart_policy'] == {'Name': 'unless-stopped', 'MaximumRetryCount': 0}, 'The runtime restart policy was not unless-stopped'
    killed = command('docker', 'exec', container, 'python', '-c', 'import os, signal; os.kill(1, signal.SIGTERM)', check=False)
    record('pid1_exit_command', {'exit': killed.returncode, 'signal': 'SIGTERM', 'daemon_stop': False})
    restarted = healthy(before['restarts'] + 1)
    assert restarted['id'] == before['id'], 'A different container replaced the terminated container'
    record('pid1_restarted', restarted)
    assert state()['tables'] == frozen['tables'] and state()['pdfs'] == frozen['pdfs'], 'PID1 exit/restart lost durable data'
    assert form(address, published[-1]) == expected and identities(page(address)) == published[1:], 'PID1 exit/restart lost edits or resurrected the deleted row'
    started = monotonic()
    _ = compose('stop', 'monolith')
    stopped = inspect()
    record('graceful_stop', {'seconds': round(monotonic() - started, 3), **stopped})
    assert not stopped['running'] and stopped['exit'] == 0 and not stopped['oom'], 'SIGTERM did not stop PID1 cleanly'
    sleep(2)
    assert not inspect()['running'], 'unless-stopped restarted an explicitly stopped container'
    _ = compose('start', 'monolith')
    record('started_after_stop', healthy())
    final = state()
    assert final['tables'] == frozen['tables'] and final['pdfs'] == frozen['pdfs'], 'Stop/start changed durable data'
    assert final['integrity'] == 'ok' and final['foreign_keys'] == [], 'SQLite integrity failed after lifecycle checks'
    assert all(final['files'][name]['inode'] == initial['files'][name]['inode'] for name in ['overview.sqlite3', 'overview.daily.lock', 'overview.pdfs']), 'Persistent DB, PDF directory or lock file was replaced'
    assert form(address, published[-1]) == expected and identities(page(address)) == published[1:], 'Stop/start lost edits or resurrected the deleted row'
    record('final', final)
    containers = [json.loads(line) for line in compose('ps', '-a', '--format', 'json').stdout.splitlines()]
    images = json.loads(compose('images', '--format', 'json').stdout)
    assert len(containers) == len(images) == 1 and containers[0]['Service'] == 'monolith', 'Compose did not run exactly one monolith container and image'
    record('topology', {'containers': containers, 'images': images})
    _ = compose('stop', 'monolith')
    _ = command('docker', 'cp', container + ':/data', str(directory / 'retained-data'))
    _ = command('docker', 'logs', '--timestamps', container)
    events = command('docker', 'events', '--since', report['started'], '--until', datetime.now(timezone.utc).isoformat(),
                     '--filter', 'container=' + container, '--filter', 'event=die', '--filter', 'event=start',
                     '--filter', 'event=stop', '--filter', 'event=kill', '--format', '{{json .}}').stdout
    record('events', [{'action': item['Action'], 'container': item['Actor']['ID'],
                       'exit': item['Actor']['Attributes'].get('exitCode', ''),
                       'signal': item['Actor']['Attributes'].get('signal', '')}
                      for item in map(json.loads, events.splitlines())])
    record('result', 'PASS')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    _ = parser.add_argument('directory', type=Path)
    _ = parser.add_argument('--project', default='suplaper-issue9-' + uuid4().hex[:12])
    _ = parser.add_argument('--port', default='18749')
    _ = parser.add_argument('--existing', action='store_true')
    _ = parser.add_argument('--proxy', action='store_true', help='Forward the existing host proxy into this isolated project')
    _ = parser.add_argument('--resume', type=Path, help='Continue lifecycle checks from the failed-data backup of an earlier live run')
    arguments = parser.parse_args()
    directory = arguments.directory.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    project = arguments.project
    container = project + '-monolith-1'
    image = project + ':acceptance'
    address = 'http://127.0.0.1:' + arguments.port
    os.environ.update(SUPLAPER_CONFIG=str(directory / 'config.toml'), SUPLAPER_PORT=arguments.port,
                      SEMANTIC_SCHOLAR_PAUSE='120')
    report: dict[str, Any] = {'commit': command('git', 'rev-parse', 'HEAD').stdout.strip(), 'project': project,
              'started': datetime.now(timezone.utc).isoformat(), 'address': address}
    if not arguments.existing:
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
        (directory / 'override.yaml').write_text('services:\n  monolith:\n    image: ' + image + '\n' + (
            '    environment:\n      HTTP_PROXY: ${HTTP_PROXY:-}\n      HTTPS_PROXY: ${HTTPS_PROXY:-}\n      NO_PROXY: localhost,127.0.0.1\n' if arguments.proxy else ''
        ))
    try:
        _ = compose('config', '--quiet')
        if not arguments.existing:
            _ = compose('build')
            if arguments.resume:
                buffer = BytesIO()
                with tarfile.open(fileobj=buffer, mode='w') as archive:
                    archive.add(arguments.resume / 'failed-data', arcname='.')
                _ = compose('run', '--rm', '-T', '--no-deps', '--entrypoint', 'python', 'monolith', '-c',
                        "import base64,io,sys,tarfile; tarfile.open(fileobj=io.BytesIO(base64.b64decode(sys.stdin.read()))).extractall('/data', filter='data')",
                        input=b64encode(buffer.getvalue()).decode())
            _ = compose('up', '-d', '--no-build')
        verify()
    except BaseException as error:
        record('error', str(error))
        _ = command('docker', 'logs', '--timestamps', container, check=False)
        _ = compose('stop', 'monolith')
        _ = command('docker', 'cp', container + ':/data', str(directory / 'failed-data'), check=False)
        raise
    finally:
        _ = compose('down', '--volumes', '--remove-orphans')
        _ = command('docker', 'image', 'rm', image, check=False)
        record('cleanup', {
            'containers': command('docker', 'ps', '-aq', '--filter', 'label=com.docker.compose.project=' + project).stdout.strip(),
            'volumes': command('docker', 'volume', 'ls', '-q', '--filter', 'label=com.docker.compose.project=' + project).stdout.strip(),
            'networks': command('docker', 'network', 'ls', '-q', '--filter', 'label=com.docker.compose.project=' + project).stdout.strip(),
            'image_removed': command('docker', 'image', 'inspect', image, check=False).returncode != 0,
        })
