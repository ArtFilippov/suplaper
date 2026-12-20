"""Fresh global200 oracle and five-process HTTP collection; no fake article source."""

import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path.cwd()))
from tests.suplaper.website.http_utils import cycle, site
from tests.suplaper.website.initial_utils import dates, expectation, restriction

parser = argparse.ArgumentParser()
_ = parser.add_argument('directory', type=Path)
arguments = parser.parse_args()
directory = arguments.directory.resolve()
directory.mkdir(parents=True, exist_ok=False)
queries = ('"Attention Is All You Need for KV Cache in Diffusion LLMs"', '"diffusion language models"')
report: dict[str, object] = {'started': datetime.now(timezone.utc).isoformat(), 'queries': queries, 'live_source': True}
try:
    # The oracle reads the real current union independently, before the system's search.
    expectation(directory, queries)
    with site(directory, queries, n=1, separate=True) as address:
        # Both triggers run during remote Storage writes, before any accidental 201st insert.
        restriction(directory)
        _ = cycle(address)
        selected = dates(directory, 'papers')
        expected = dates(directory, 'expected')
        with closing(sqlite3.connect(directory / 'overview.sqlite3')) as database:
            union = database.execute('SELECT count(*) FROM expected').fetchone()[0]
            counts = database.execute('SELECT count(*), count(DISTINCT paper_id) FROM papers').fetchone()
    report.update(union=union, stored=counts[0], unique=counts[1], selected=selected, expected=expected)
    assert union > 200 and counts == (200, 200) and selected == expected, 'Remote initial collection did not persist the freshest global200 union before insertion'
    report['result'] = 'PASS'
except BaseException as error:
    report['error'] = str(error)
    raise
finally:
    (directory / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(report, ensure_ascii=False), flush=True)
