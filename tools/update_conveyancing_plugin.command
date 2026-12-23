#!/bin/sh
# macOS launcher for an explicit local refresh from the committed checkout.
set -eu
cd "$(dirname "$0")/.."
export PATH="$HOME/.npm-global/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
exec python3.12 tools/sync_local_plugin.py --home "$HOME/.codex"
