#!/bin/bash

#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

# Run the unit tests in containers: only podman is needed.
#   tests/unit/run.sh          every Python version of the NS8 core, then the browser code
#   tests/unit/run.sh 3.11     this Python version only
#   tests/unit/run.sh ui       the browser code only (Node test runner)

set -e

root=$(cd "$(dirname "$0")/../.." && pwd)
# 3.11 on Rocky Linux 9, 3.13 on Debian 13
versions=("$@")
if [ ${#versions[@]} -eq 0 ]; then
    versions=(3.11 3.13 ui)
fi

for version in "${versions[@]}"; do
    if [ "${version}" = "ui" ]; then
        echo "== UI, Node test runner"
        podman run --rm --security-opt label=disable --volume "${root}:/src:ro" --workdir /src \
            docker.io/library/node:26-slim node --test tests/unit/ui/
        continue
    fi
    echo "== Python ${version}"
    # Read-only and no bytecode: a __pycache__ in imageroot would enter a local image build
    podman run --rm --security-opt label=disable --volume "${root}:/src:ro" --workdir /src \
        --env PYTHONDONTWRITEBYTECODE=1 "docker.io/library/python:${version}-slim" \
        sh -c 'pip install -q --root-user-action=ignore --disable-pip-version-check -r tests/unit/pythonreq.txt &&
            exec python -m pytest -q -p no:cacheprovider tests/unit/module'
done
