#!/usr/bin/env bash
# Start the course site with working Run buttons.
cd "$(dirname "$0")/.."
. .devcontainer/env.sh
exec python3 server/serve.py
