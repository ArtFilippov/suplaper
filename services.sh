#!/usr/bin/env bash
set -euo pipefail
root="$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")"
if (( $# == 0 )); then
    set -- up --build -d --wait --wait-timeout 180
fi
exec docker compose --project-directory "$root" -f "$root/compose.micro.yaml" "$@"
