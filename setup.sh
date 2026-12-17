#!/usr/bin/env bash
set -euo pipefail

# One-command setup for native WSL Ubuntu / Ubuntu Linux (NO Docker).
# Usage from PowerShell: wsl -d Ubuntu bash setup.sh

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export REPO_PATH="$SCRIPT_DIR"

exec bash "$SCRIPT_DIR/infra/setup-wsl-ubuntu.sh"
