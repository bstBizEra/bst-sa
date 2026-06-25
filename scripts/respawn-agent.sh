#!/usr/bin/env bash
# Canonical respawn wrapper for bst-agent panes.
# Ensures uv is on PATH before launching claude --continue.
# One-time symlink alternative: sudo ln -s /opt/bst_Intel_VC/.venv_hub/bin/uv /usr/local/bin/uv
export PATH="/opt/bst_Intel_VC/.venv_hub/bin:$PATH"
exec claude --continue "$@"
