#!/bin/sh
# Builds mac/dist/Sidedeck.app. Add --install to put it in Applications and open it.
set -e
cd "$(dirname "$0")"
(cd ../phone && npm install && npm run build)
uv run --project ../server pyinstaller --noconfirm --clean --log-level ERROR Sidedeck.spec
if [ "$1" != "--install" ]; then
  echo "Built mac/dist/Sidedeck.app. Drag it to Applications."
  exit
fi
# Ask the running copy to quit, and wait, so its files aren't swapped while in use.
osascript -e 'if application id "io.github.ryu915.sidedeck" is running then tell application id "io.github.ryu915.sidedeck" to quit' || true
for _ in 1 2 3 4 5 6 7 8 9 10; do pgrep -qf "/Applications/Sidedeck.app" || break; sleep 1; done
if pgrep -qf "/Applications/Sidedeck.app"; then echo "Quit Sidedeck first, then try again."; exit 1; fi
rm -rf /Applications/Sidedeck.app
ditto dist/Sidedeck.app /Applications/Sidedeck.app
open /Applications/Sidedeck.app
echo "Installed and opened. Grant its permissions again in System Settings."
