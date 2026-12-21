"""Five-service local acceptance: database-free brail probe, fresh search and isolated recovery."""

import argparse
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from time import monotonic, sleep
from typing import Any
from uuid import uuid4

sys.path.insert(0, str(Path.cwd()))
from tests.suplaper.website.daily_utils import identities
from tests.suplaper.website.http_utils import page
from tests.suplaper.website.review_utils import form, status, submission


def command(*arguments: str) -> str:
    result = subprocess.run(arguments, capture_output=True, text=True, timeout=1200)
    with (directory / "commands.log").open("a", encoding="utf-8") as stream:
        _ = stream.write(f"$ {list(arguments)!r}\nexit={result.returncode}\n{result.stdout}{result.stderr}\n")
    if result.returncode:
        raise RuntimeError(f"Command failed: {arguments}; {result.stderr}")
    return result.stdout


def compose(*arguments: str) -> str:
    return command("bash", "services.sh", "-p", project, "-f", str(directory / "override.yaml"), *arguments)


def record(name: str, value: Any) -> None:
    report[name] = value
    _ = (directory / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(name + ": " + json.dumps(value, ensure_ascii=False), flush=True)


def snapshot() -> dict[str, Any]:
    return json.loads(compose("exec", "-T", "storage", "python", "-c", """import json, sqlite3
from contextlib import closing
with closing(sqlite3.connect('/data/overview.sqlite3')) as database:
    print(json.dumps({table: list(database.execute('SELECT * FROM ' + table))
        for table in ('papers', 'texts', 'analyses', 'rows', 'deletions', 'failures', 'collection', 'schedule')}, ensure_ascii=False))
"""))


def sql(content: str) -> None:
    _ = compose("exec", "-T", "storage", "python", "-c", """import sqlite3, sys
from contextlib import closing
with closing(sqlite3.connect('/data/overview.sqlite3')) as database, database:
    database.executescript(sys.argv[1])
""", content)


def health() -> None:
    containers = [json.loads(line) for line in command(
        "docker", "inspect", "--format",
        '{"service":{{json (index .Config.Labels "com.docker.compose.service")}},"health":{{json .State.Health.Status}},"user":{{json .Config.User}},"mounts":{{json .Mounts}}}',
        *compose("ps", "-q").split()
    ).splitlines()]
    observed = {item["service"]: item["health"] for item in containers}
    if len(containers) != 5 or observed != {name: "healthy" for name in services}:
        raise RuntimeError(f"Expected exactly five healthy services: {observed}")
    record(project + "_health", observed)
    model = next(item for item in containers if item["service"] == "ml")
    mount = next(item for item in model["mounts"] if item["Destination"] == "/auth/opencode")
    domain = compose("exec", "-T", "ml", "python", "-c", "import os; print(os.environ['SUPLAPER_DOMAIN'])").strip()
    if mount["RW"] or domain != os.environ["SUPLAPER_DOMAIN"]:
        raise RuntimeError("ML lost its read-only authorization or domain description")
    record(project + "_ml", {"user": model["user"], "auth": mount, "domain": domain})


def completed() -> dict[str, Any]:
    deadline = monotonic() + 900
    while monotonic() < deadline:
        logs = compose("logs", "--no-color", "webmaster")
        if "Background work failed:" in logs:
            raise RuntimeError(logs)
        state = snapshot()
        if state["schedule"]:
            return state
        sleep(2)
    raise RuntimeError("Automatic initial collection and daily analysis did not finish")


def start() -> None:
    _ = compose("start")
    deadline = monotonic() + 180
    while monotonic() < deadline:
        statuses = command("docker", "inspect", "--format", "{{.State.Health.Status}}", *compose("ps", "--all", "--quiet").split()).splitlines()
        if statuses == ["healthy"] * 5:
            return
        sleep(2)
    raise RuntimeError("The five services did not become healthy after start")


def cycle() -> None:
    with closing(HTTPConnection("127.0.0.1", port, timeout=900)) as connection:
        connection.request("POST", "/cycle", b"")
        with connection.getresponse() as response:
            content = response.read().decode("utf-8")
            if response.status != 303 or response.getheader("Location") != "/":
                raise RuntimeError(f"External cycle did not redirect: HTTP {response.status}: {content}")


def preflight() -> None:
    name = project + "-probe"
    created = False
    try:
        _ = compose("run", "--detach", "--no-deps", "--name", name, "--publish", f"127.0.0.1:{port}:8003", "ml")
        created = True
        deadline = monotonic() + 120
        while monotonic() < deadline:
            if command("docker", "inspect", "--format", "{{.State.Health.Status}}", name).strip() == "healthy":
                break
            sleep(2)
        else:
            raise RuntimeError("Standalone ML probe did not become ready")
        result = json.loads(command("uv", "run", "--locked", "python", "-m", "suplaper.main.probe", arguments.source, "--url", address, "--timeout", "300"))
        record("preflight", {"source": arguments.source, "result": result, "database": "Storage and Web Master never started"})
    finally:
        if created:
            _ = command("docker", "rm", "--force", name)


def live() -> None:
    _ = compose("up", "--no-build", "-d", "--wait")
    health()
    state = completed()
    record("live_state", state)
    published = identities(page(address))
    if not published or not state["analyses"]:
        raise RuntimeError("Fresh search did not produce a real analysis visible in the GUI")
    for identity, result in state["analyses"]:
        if {name: value for name, value in form(address, identity).items() if name != "comment"} != json.loads(result):
            raise RuntimeError("The external GUI differs from the saved model result")
    record("live_inputs", {identity: {"characters": len(content), "sha256": sha256(content.encode()).hexdigest()} for identity, content in state["texts"]})
    record("live", "PASS: fresh Semantic Scholar -> text -> brail -> Storage -> GUI")


def fixture() -> None:
    metadata = json.dumps({
        "paperId": "issue16-recovery", "title": "Isolated image detection recovery fixture",
        "year": datetime.now(timezone.utc).year, "citationCount": 0,
        "abstract": "A controlled integration fixture about AI-generated image detection. A detector classifies synthetic images generated by GAN and diffusion models. No experimental measurements or code are provided."
    })
    _ = compose("exec", "-T", "storage", "python", "-c", """import json, sys
from urllib.request import Request, urlopen
with urlopen(Request('http://127.0.0.1:8001/collection', data=json.dumps({
    'papers': [sys.argv[1]], 'boundary': sys.argv[2]
}).encode(), method='PUT', headers={'Content-Type': 'application/json'}), timeout=10) as response:
    print(response.read().decode())
""", metadata, datetime.now(timezone.utc).isoformat())
    record("recovery_source", "Synthetic isolated metadata via Storage REST; NOT a fresh Semantic Scholar search")


def recovery() -> None:
    os.environ["SUPLAPER_OPENCODE_DIRECTORY"] = str(directory / "authorization")
    _ = compose("up", "--no-build", "-d", "--wait", "storage")
    fixture()
    _ = compose("up", "--no-build", "-d", "--wait")
    health()
    before = completed()
    if before["analyses"] or before["rows"] or not before["texts"] or len(before["failures"]) != 1 or "Expected OpenCode OAuth credentials" not in str(before["failures"]):
        raise RuntimeError("The controlled OAuth failure lost progress or became successful")
    record("oauth_failure", before)
    _ = compose("stop")
    start()
    if snapshot() != before:
        raise RuntimeError("Stop/start lost the failure or repeated the same completed daily slot")
    record("failed_attempt_after_restart", "PASS: same failure, text and schedule; no successful analysis")
    os.environ["SUPLAPER_OPENCODE_DIRECTORY"] = authorization
    _ = compose("up", "--no-build", "-d", "--wait", "--force-recreate", "ml")
    sql("CREATE TRIGGER publication BEFORE INSERT ON rows BEGIN SELECT RAISE(FAIL, 'issue16 publication outage'); END;")
    cycle()
    analyzed = snapshot()
    if len(analyzed["analyses"]) != 1 or analyzed["rows"] or len(analyzed["failures"]) != 2 or "issue16 publication outage" not in str(analyzed["failures"]):
        raise RuntimeError("Real brail did not recover before the controlled publication outage")
    record("analysis_before_publication", analyzed)
    sql("DROP TRIGGER publication;" + "".join(
        f"CREATE TRIGGER guard_{table}_{operation} BEFORE {operation} ON {table} BEGIN SELECT RAISE(FAIL, 'Successful work repeated'); END;"
        for table in ("analyses", "texts") for operation in ("INSERT", "UPDATE", "DELETE")
    ))
    _ = compose("stop", "ml", "collector")
    cycle()
    identity = "issue16-recovery"
    if identities(page(address)) != [identity] or snapshot()["failures"] != analyzed["failures"]:
        raise RuntimeError("Publication recovery required ML/text or lost the failure history")
    original = form(address, identity)
    if {name: value for name, value in original.items() if name != "comment"} != json.loads(dict(analyzed["analyses"])[identity]):
        raise RuntimeError("Publication recovery changed the saved model fields in the GUI")
    record("recovered_model_form", original)
    record("publication_without_ml_or_collector", "PASS: SQL guards reject repeated work; both services stopped")
    revised = {**original, "summary": "Ручная правка #16 <>&", "comment": "Сохранить после остановки и пересоздания"}
    _ = submission(address, "/save?paperId=" + identity, revised)
    _ = compose("stop")
    start()
    if form(address, identity) != revised:
        raise RuntimeError("Stop/start lost the user's revision")
    record("revision_after_restart", revised)
    _ = submission(address, "/delete?paperId=" + identity, {})
    _ = compose("down")
    _ = compose("up", "--no-build", "-d", "--wait")
    cycle()
    final = snapshot()
    if identity in identities(page(address)) or status(address, "/edit?paperId=" + identity, method="GET", body=b"") != 404:
        raise RuntimeError("Container recreation or repeated publication restored the deleted row")
    if any(final[table] != analyzed[table] for table in ("papers", "texts", "analyses", "failures", "collection", "schedule")):
        raise RuntimeError("Container recreation lost progress or repeated successful analysis")
    record("recovery_final", final)
    record("recovery", "PASS: OAuth failure -> real brail -> publication outage -> revision -> deletion -> recreation")


def cleanup(name: str) -> None:
    try:
        _ = (directory / (name + "-containers.log")).write_text(compose("logs", "--no-color"), encoding="utf-8")
    finally:
        _ = compose("down", "--volumes", "--remove-orphans")


parser = argparse.ArgumentParser(description=__doc__)
_ = parser.add_argument("directory", type=Path, help="New evidence directory; existing directories are rejected")
_ = parser.add_argument("--source", default="https://arxiv.org/pdf/1912.11035", help="Standalone real ML probe input (text, PDF or PDF URL)")
_ = parser.add_argument("--pause", type=float, default=60)
_ = parser.add_argument("--query", help="Optional narrow live query; default is the three configured image-detection phrases")
arguments = parser.parse_args()
directory = arguments.directory.resolve()
directory.mkdir(parents=True, exist_ok=False)
project = "suplaper16-" + uuid4().hex[:10]
image = project + ":local"
services = ("storage", "collector", "ml", "gui", "webmaster")
authorization = str(Path(os.environ.get("SUPLAPER_OPENCODE_DIRECTORY", str(Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local/share"))) / "opencode"))).resolve())
if not (Path(authorization) / "auth.json").is_file():
    parser.error("Host OpenCode auth.json is missing; authorize before acceptance")
with socket.socket() as connection:
    connection.bind(("127.0.0.1", 0))
    port = connection.getsockname()[1]
address = f"http://127.0.0.1:{port}"
queries = [arguments.query] if arguments.query else ['"AI-generated image detection"', '"synthetic image detection"', '"diffusion-generated image detection"']
_ = (directory / "config.toml").write_text(
    f'queries = {json.dumps(queries)}\ndatabase = "/data/overview.sqlite3"\nhost = "0.0.0.0"\nport = 8000\nn = 1\nweekly_day = "mon"\nweekly_time = "03:00"\ndaily_time = "04:00"\ntimezone = "UTC"\n', encoding="utf-8"
)
os.environ.update({
    "SUPLAPER_CONFIG": str(directory / "config.toml"), "SUPLAPER_PORT": str(port),
    "SUPLAPER_UID": str(os.getuid()), "SUPLAPER_GID": str(os.getgid()),
    "SUPLAPER_OPENCODE_DIRECTORY": authorization, "SEMANTIC_SCHOLAR_PAUSE": str(arguments.pause),
    "SUPLAPER_DOMAIN": os.environ.get("SUPLAPER_DOMAIN", "") or "AI-generated image detection: GAN and diffusion images, datasets, benchmarks and detector robustness. Exclude video, audio and AI text."
})
override = ["services:"]
for name in services:
    override.extend([f"  {name}:", f"    image: {image}", "    environment:", "      NO_PROXY: localhost,127.0.0.1,storage,collector,ml,gui,webmaster"])
    for variable in ("HTTP_PROXY", "HTTPS_PROXY"):
        if os.environ.get(variable):
            override.append(f"      {variable}: {json.dumps(os.environ[variable])}")
_ = (directory / "override.yaml").write_text("\n".join(override) + "\n", encoding="utf-8")
(directory / "authorization").mkdir(mode=0o700)
_ = (directory / "authorization/auth.json").write_text('{"openai":{"type":"api","key":"synthetic-invalid-oauth"}}\n', encoding="utf-8")
(directory / "authorization/auth.json").chmod(0o600)
report: dict[str, Any] = {"started": datetime.now(timezone.utc).isoformat(), "project": project, "queries": queries, "model": "brail gpt-6-luna / low"}
try:
    record("checkout", {
        "commit": command("git", "rev-parse", "HEAD").strip(),
        "submodules": command("git", "submodule", "status").splitlines(),
        "sha256": {name: sha256(Path(name).read_bytes()).hexdigest() for name in (
            "docs/verification/issue-16-probe.py", "services.sh", "compose.micro.yaml", "Dockerfile",
            "src/suplaper/main/model.py", "src/suplaper/model/article.py"
        )}
    })
    _ = compose("build", "storage")
    try:
        preflight()
    finally:
        cleanup("preflight")
    try:
        live()
    except Exception as error:
        record("live_blocked", str(error))
        record("live_blocked_state", snapshot())
    finally:
        cleanup("live")
    project += "-recovery"
    try:
        recovery()
    finally:
        cleanup("recovery")
    if "live_blocked" in report:
        raise RuntimeError("Acceptance BLOCKED: fresh source chain failed; see report.json. Recovery results do not replace it.")
    record("acceptance", "PASS")
except Exception as error:
    record("blocked", str(error))
    raise
