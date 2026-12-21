"""Check read-only OAuth directory replacement with synthetic credentials only."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time


def credentials(path: Path, access: str) -> None:
    temporary = path.with_suffix(".next")
    _ = temporary.write_text(json.dumps({"openai": {
        "type": "oauth", "access": access, "refresh": "fixture",
        "expires": int((time.time() + 3600) * 1000), "accountId": "fixture"
    }}), encoding="utf-8")
    temporary.chmod(0o600)
    _ = temporary.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    _ = parser.add_argument("image", help="Built suplaper Docker image")
    arguments = parser.parse_args()
    with TemporaryDirectory() as directory:
        path = Path(directory) / "opencode"
        path.mkdir(mode=0o700)
        credentials(path / "auth.json", "first")
        with subprocess.Popen([
            "docker", "run", "--rm", "--interactive", "--network", "none",
            "--user", f"{os.getuid()}:{os.getgid()}",
            "--mount", f"type=bind,source={path},target=/auth/opencode,readonly",
            "--env", "XDG_DATA_HOME=/auth", "--entrypoint", "python", arguments.image,
            "-c", "import os; from brail.provider.opencode_provider import OpenCodeTokenProvider; "
            "provider = OpenCodeTokenProvider(); "
            "print(provider.get_access_token() == 'first', flush=True); input(); "
            "print(provider.get_access_token() == 'second', flush=True); "
            "print(bool(os.statvfs('/auth/opencode').f_flag & os.ST_RDONLY), flush=True)"
        ], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:
            if process.stdout is None:
                raise RuntimeError("The auth probe has no stdout")
            first = process.stdout.readline().strip()
            credentials(path / "auth.json", "second")
            output, error = process.communicate(input="\n", timeout=30)
            if process.returncode != 0 or [first, *output.splitlines()] != ["True", "True", "True"]:
                raise RuntimeError(f"Read-only OAuth replacement was not observed: {first!r} {output!r} {error}")
    print(json.dumps({"initial_credentials": True, "atomic_replacement_visible": True,
                      "directory_read_only": True, "uid": os.getuid(), "gid": os.getgid()}))


if __name__ == "__main__":
    main()
