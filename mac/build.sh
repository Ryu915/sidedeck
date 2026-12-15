#!/bin/sh
# Builds mac/dist/Sidedeck.app
set -e
cd "$(dirname "$0")"
(cd ../phone && npm install && npm run build)
uv run --project ../server pyinstaller --noconfirm --clean --log-level ERROR Sidedeck.spec
echo "Built mac/dist/Sidedeck.app. Drag it to Applications."
