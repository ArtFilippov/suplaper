"""Isolated production Compose acceptance with real Scholar and brail; no stubs."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
from contextlib import closing
from time import monotonic, sleep
from typing import Any
from urllib.error import HTTPError
from urllib.request import urlopen
from uuid import uuid4

sys.path.insert(0, str(Path.cwd()))
from tests.suplaper.website.daily_utils import identities
from tests.suplaper.website.http_utils import page
from tests.suplaper.website.review_utils import form, status, submission


def command(*arguments: str) -> str:
    result = subprocess.run(arguments, capture_output=True, text=True, timeout=600)
    with (directory / "commands.log").open("a", encoding="utf-8") as stream:
        _ = stream.write(f"$ {list(arguments)!r}\nexit={result.returncode}\n{result.stdout}{result.stderr}\n")
    if result.returncode:
        raise RuntimeError(f"Command failed: {arguments}; {result.stderr}")
    return result.stdout


def compose(*arguments: str) -> str:
    return command("docker", "compose", "-p", project, "-f", source, "-f", str(directory / "override.yaml"), *arguments)


def record(name: str, value: Any) -> None:
    report[name] = value
    _ = (directory / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(name + ": " + json.dumps(value, ensure_ascii=False), flush=True)


def snapshot() -> dict[str, Any]:
    return json.loads(compose("exec", "-T", storage, "python", "-c", """import json, sqlite3
from contextlib import closing
with closing(sqlite3.connect('/data/overview.sqlite3')) as database:
    print(json.dumps({
        'papers': list(database.execute('SELECT paper_id, metadata FROM papers')),
        'texts': list(database.execute('SELECT paper_id, content FROM texts')),
        'analyses': list(database.execute('SELECT paper_id, result FROM analyses')),
        'rows': list(database.execute('SELECT paper_id, added, content FROM rows')),
        'deletions': list(database.execute('SELECT * FROM deletions')),
        'failures': list(database.execute('SELECT paper_id, reason FROM failures')),
        'collection': list(database.execute('SELECT * FROM collection')),
        'schedule': list(database.execute('SELECT * FROM schedule'))
    }, ensure_ascii=False))
"""))


def ready() -> None:
    deadline = monotonic() + 120
    while monotonic() < deadline:
        try:
            if "<table>" in page(address):
                return
        except OSError:
            pass
        sleep(1)
    raise RuntimeError("The external GUI did not become available")


def cycle() -> None:
    try:
        with urlopen(address + "/cycle", data=b"", timeout=900) as response:
            _ = response.read()
    except HTTPError as error:
        with error:
            raise RuntimeError(f"External /cycle HTTP {error.code}: {error.read().decode('utf-8')}") from error


def seed() -> None:
    with closing(sqlite3.connect(arguments.saved.resolve().as_uri() + "?mode=ro", uri=True)) as database:
        papers = list(database.execute("SELECT paper_id, metadata, abstract FROM papers"))
    _ = compose("exec", "-T", storage, "python", "-c", """import json, sqlite3, sys
from contextlib import closing
with closing(sqlite3.connect('/data/overview.sqlite3')) as database, database:
    database.executemany('INSERT INTO papers VALUES (?, ?, ?) ON CONFLICT(paper_id) DO NOTHING', json.loads(sys.argv[1]))
    database.execute('INSERT INTO collection VALUES (1, ?) ON CONFLICT(singleton) DO UPDATE SET completed = excluded.completed', (sys.argv[2],))
""", json.dumps(papers), datetime.now(timezone.utc).isoformat())
    record("saved_metadata", {"file": str(arguments.saved), "papers": len(papers), "live_search": False})


def acceptance() -> None:
    _ = compose("build", storage)
    if arguments.saved:
        _ = compose("up", "-d", "--no-build", "--wait", storage)
        seed()
        if arguments.mode == "monolith":
            _ = (directory / "override.yaml").write_text("\n".join(override[:-1]) + "\n", encoding="utf-8")
    _ = compose("up", "-d", "--no-build", "--wait")
    ready()
    deadline = monotonic() + 900
    while monotonic() < deadline:
        logs = compose("logs", "--no-color")
        if "Background work failed:" in logs:
            record("blocked_state", snapshot())
            raise RuntimeError(logs)
        state = snapshot()
        if state["schedule"]:
            break
        sleep(2)
    else:
        raise RuntimeError("Automatic initial collection and daily analysis did not finish")
    record("initial", state)
    record("inputs", {identity: {"characters": len(content), "sha256": sha256(content.encode()).hexdigest()} for identity, content in state["texts"]})
    published = identities(page(address))
    if not published or not state["analyses"] or state["failures"]:
        raise RuntimeError("Real analysis did not publish an error-free overview row")
    identity = published[0]
    original = form(address, identity)
    if {name: value for name, value in original.items() if name != "comment"} != json.loads(dict(state["analyses"])[identity]):
        raise RuntimeError("The external form did not preserve the saved model fields")
    record("model_form", original)
    revised = {**original, "summary": "Ручная правка #15 <>&", "comment": "Сохранить после рестарта"}
    _ = submission(address, "/save?paperId=" + identity, revised)
    _ = compose("up", "-d", "--no-build", "--force-recreate", "--wait")
    ready()
    if form(address, identity) != revised:
        raise RuntimeError("The GUI lost the user's revision after restart")
    record("revision_after_restart", form(address, identity))
    _ = submission(address, "/delete?paperId=" + identity, {})
    _ = compose("up", "-d", "--no-build", "--force-recreate", "--wait")
    ready()
    if arguments.saved:
        seed()
    cycle()
    if identity in identities(page(address)) or status(address, "/edit?paperId=" + identity, method="GET", body=b"") != 404:
        raise RuntimeError("The deleted row reappeared after restart and a repeated cycle")
    final = snapshot()
    if any(dict(final["analyses"]).get(identity) != result for identity, result in state["analyses"]) or final["failures"]:
        raise RuntimeError("A successful real analysis was recalculated")
    record("final", final)
    record("acceptance", "SAVED-DATA PASS; LIVE SOURCE NOT VERIFIED" if arguments.saved else "PASS")


parser = argparse.ArgumentParser(description=__doc__)
_ = parser.add_argument("directory", type=Path)
_ = parser.add_argument("--mode", choices=("monolith", "micro"), default="monolith")
_ = parser.add_argument("--pause", type=float, default=60)
_ = parser.add_argument("--query", help="Optional narrow live query; default is the three configured image-detection phrases")
_ = parser.add_argument("--saved", type=Path, help="Diagnostic only: copy metadata from an isolated SQLite snapshot; NOT a live source test")
arguments = parser.parse_args()
directory = arguments.directory.resolve()
directory.mkdir(parents=True, exist_ok=False)
project = "suplaper15-" + uuid4().hex[:10]
source = "compose.yaml" if arguments.mode == "monolith" else "compose.micro.yaml"
storage = "monolith" if arguments.mode == "monolith" else "storage"
services = ("monolith",) if arguments.mode == "monolith" else ("storage", "collector", "ml", "gui", "webmaster")
with socket.socket() as connection:
    connection.bind(("127.0.0.1", 0))
    port = connection.getsockname()[1]
address = f"http://127.0.0.1:{port}"
queries = [arguments.query] if arguments.query else ['"AI-generated image detection"', '"synthetic image detection"', '"diffusion-generated image detection"']
_ = (directory / "config.toml").write_text(
    f'queries = {json.dumps(queries)}\ndatabase = "/data/overview.sqlite3"\nhost = "0.0.0.0"\nport = 8000\nn = {2 if arguments.saved else 1}\nweekly_day = "mon"\nweekly_time = "03:00"\ndaily_time = "04:00"\ntimezone = "UTC"\n', encoding="utf-8"
)
os.environ.update({
    "SUPLAPER_CONFIG": str(directory / "config.toml"), "SUPLAPER_PORT": str(port),
    "SUPLAPER_UID": str(os.getuid()), "SUPLAPER_GID": str(os.getgid()),
    "SEMANTIC_SCHOLAR_PAUSE": str(arguments.pause)
})
override = ["services:"]
for name in services:
    override.extend([f"  {name}:", f"    image: {project}:local", "    environment:", "      NO_PROXY: localhost,127.0.0.1,storage,collector,ml,gui,webmaster"])
    for variable in ("HTTP_PROXY", "HTTPS_PROXY"):
        if os.environ.get(variable):
            override.append(f"      {variable}: {json.dumps(os.environ[variable])}")
if arguments.saved and arguments.mode == "monolith":
    override.append('    command: ["/config/config.toml", "--manual"]')
_ = (directory / "override.yaml").write_text("\n".join(override) + "\n", encoding="utf-8")
report: dict[str, Any] = {"mode": arguments.mode, "project": project, "started": datetime.now(timezone.utc).isoformat(), "queries": queries, "source": "saved isolated metadata; no live search" if arguments.saved else "real Semantic Scholar", "model": "brail gpt-6-luna / low", "domain": os.environ.get("SUPLAPER_DOMAIN", "") or "default AI-generated image detection"}
try:
    acceptance()
except Exception as error:
    record("blocked", str(error))
    raise
finally:
    try:
        _ = (directory / "containers.log").write_text(compose("logs", "--no-color"), encoding="utf-8")
    finally:
        _ = compose("down", "--volumes")
