"""Read-only provenance audit of stopped #9 live datasets; TLS CONNECT sends no API request."""

import argparse
from base64 import b64encode
from contextlib import closing
import hashlib
from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import sqlite3
import ssl
from typing import Any
from urllib.parse import unquote, urlsplit

from pypdf import PdfReader


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def dataset(directory: Path, backup: str, phase: str) -> dict[str, Any]:
    report = json.loads((directory / 'report.json').read_text())
    path = directory / backup / 'overview.sqlite3'
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True)) as database:
        names = [row[0] for row in database.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        tables = {name: digest(json.dumps(database.execute('SELECT * FROM "' + name.replace('"', '""') + '" ORDER BY rowid').fetchall(), ensure_ascii=False).encode()) for name in names}
        assert tables == report[phase]['tables'], 'The stopped database differs from its recorded live snapshot'
        assert database.execute('PRAGMA integrity_check').fetchone() == ('ok',), 'The stopped SQLite database is corrupt'
        assert database.execute('PRAGMA foreign_key_check').fetchall() == [], 'The stopped SQLite database has broken references'
        texts = dict(database.execute('SELECT paper_id, content FROM texts'))
        sources = {}
        for identity, metadata, abstract in database.execute('SELECT paper_id, metadata, abstract FROM papers ORDER BY paper_id'):
            document = json.loads(metadata)
            sources[identity] = {
                'title': document['title'], 'url': document['url'], 'external_ids': document['externalIds'],
                'pdf': document['openAccessPdf']['url'], 'metadata_sha256': digest(metadata.encode()),
                'abstract_sha256': digest(abstract.encode()), 'abstract_characters': len(abstract),
                'text_sha256': digest(texts[identity].encode()), 'text_characters': len(texts[identity]),
            }
        schema = dict.fromkeys(('relevance', 'affiliations', 'code', 'advantages', 'disadvantages', 'datasets', 'results', 'resources', 'input', 'summary', 'motivation'), '')
        assert all(json.loads(result) == schema for _, result in database.execute('SELECT * FROM analyses')), 'The original analysis is not the final Blank result'
        rows = {identity: (json.loads(content), added) for identity, content, added in database.execute('SELECT paper_id, content, added FROM rows')}
        deleted = [row[0] for row in database.execute('SELECT paper_id FROM deletions')]
        visible = [identity for identity in rows if identity not in deleted]
        assert len(visible) == 1 and len(deleted) == 1, 'The edit/delete dataset lost its two distinct rows'
        expected = {name: name + ': Docker Монолит <>&"\n+%' for name in (*schema, 'comment')}
        assert {name: rows[visible[0]][0][name] for name in expected} == expected, 'The twelve stored GUI edits differ from the HTTP form'
        triggers = [row[0] for row in database.execute("SELECT name FROM sqlite_master WHERE type='trigger' ORDER BY name")]
        assert triggers == ['final_analysis', 'final_insert', 'final_result', 'final_text'], 'The four finality guards are missing'
    pdfs = {}
    for path in sorted(path.with_suffix('.pdfs').glob('*.pdf')):
        identity = path.stem.removeprefix('paper-')
        with path.open('rb') as stream:
            content = '\n'.join(page.extract_text() for page in PdfReader(stream).pages)
        assert content == texts[identity], 'The saved ML input differs from the complete PDF extraction'
        pdfs[identity] = {'sha256': digest(path.read_bytes()), 'bytes': path.stat().st_size, 'characters': len(content), 'full_text_matches': True}
    assert pdfs == report[phase]['pdfs'], 'The stopped PDF differs from the recorded live artifact'
    return {'report_sha256': digest((directory / 'report.json').read_bytes()), 'database_sha256': digest((directory / backup / 'overview.sqlite3').read_bytes()),
            'tables': tables, 'sources': sources, 'pdfs': pdfs, 'visible': visible, 'deleted': deleted,
            'triggers': triggers, 'twelve_edits_match': True, 'integrity': 'ok', 'foreign_keys': []}


def tunnel() -> dict[str, Any]:
    proxy = urlsplit(os.environ['HTTPS_PROXY'])
    assert proxy.scheme == 'http' and proxy.hostname, 'The configured proxy is not an HTTP CONNECT endpoint'
    headers: dict[str, str] = {}
    if proxy.username:
        headers['Proxy-Authorization'] = 'Basic ' + b64encode((unquote(proxy.username) + ':' + unquote(proxy.password or '')).encode()).decode()
    context = ssl.create_default_context()
    with closing(HTTPSConnection(proxy.hostname, proxy.port or 80, timeout=40, context=context)) as connection:
        connection.set_tunnel('api.semanticscholar.org', 443, headers=headers)
        connection.connect()
        assert connection.sock is not None, 'The proxy did not establish a TLS socket'
        certificate = connection.sock.getpeercert()
        assert certificate, 'The peer did not present a validated certificate'
        return {'proxy_scheme': proxy.scheme, 'proxy_port': proxy.port, 'authenticated': bool(headers),
                'target': 'api.semanticscholar.org:443', 'hostname_checked': context.check_hostname,
                'certificate_required': context.verify_mode == ssl.CERT_REQUIRED,
                'tls': connection.sock.version(), 'subject': certificate['subject'], 'issuer': certificate['issuer'],
                'san': certificate['subjectAltName'], 'expires': certificate['notAfter'], 'api_requests': 0}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    _ = parser.add_argument('source', type=Path)
    _ = parser.add_argument('fresh', type=Path)
    _ = parser.add_argument('--output', default='-')
    arguments = parser.parse_args()
    source = dataset(arguments.source.resolve(), 'failed-data', 'edited_deleted')
    fresh = dataset(arguments.fresh.resolve(), 'retained-data', 'final')
    baseline = json.loads(Path('docs/verification/issue-9-docker-results.json').read_text())
    assert source['tables'] == baseline['final_table_sha256'], 'The original live snapshot differs from the committed author evidence'
    assert source['sources'] == fresh['sources'] and source['pdfs'] == fresh['pdfs'], 'The fresh production source differs from the original live articles'
    report = json.loads((arguments.fresh / 'report.json').read_text())
    assert report['result'] == 'PASS' and 'continued_from' not in report, 'The independent run was not a fresh successful collection'
    assert report['cleanup'] == {'containers': '', 'volumes': '', 'networks': '', 'image_removed': True}, 'The fresh project left Docker resources'
    assert all(report[phase]['tables'] == fresh['tables'] for phase in ('edited_deleted', 'post_recreate', 'final')), 'Lifecycle changed persistent data'
    content = json.dumps({'source_audit': source, 'fresh_audit': fresh,
                      'fresh_commands_sha256': digest((arguments.fresh / 'commands.log').read_bytes()),
                      'fresh_runtime': {name: report[name] for name in ('commit', 'project', 'started', 'address', 'runtime', 'initial', 'recreated', 'repeat_cycle', 'pid1_exit_command', 'pid1_restarted', 'graceful_stop', 'started_after_stop', 'topology', 'events', 'cleanup')},
                      'tls_connect': tunnel(), 'result': 'PASS'}, ensure_ascii=False, indent=2) + '\n'
    if arguments.output == '-':
        print(content, end='')
    else:
        _ = Path(arguments.output).write_text(content, encoding='utf-8')
        print('PASS: stopped live artifacts, ten table hashes, twelve edits, PDF and verified TLS CONNECT; API requests=0')
