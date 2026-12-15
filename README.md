# Sidedeck

Turns a spare phone into a control panel for a Mac: Spotify controls, WhatsApp shortcuts and app launchers, over home Wi-Fi.

It controls the apps already open on the Mac, so it needs no Spotify Premium, API keys or cloud service.
Not affiliated with Spotify or WhatsApp.

## Features

- Play, pause, skip, seek, volume, shuffle and repeat for the Spotify desktop app
- Live song title, artist and cover
- Mac volume, mute, lock, screen off and screenshots
- Media keys for other apps, such as YouTube in a browser
- Live CPU, memory, storage, battery and network figures
- Open favourite WhatsApp chats on the Mac, and see the unread count
- Open chosen Mac apps with one tap
- Pair by QR code, and reconnect automatically

## Built with

Python (FastAPI, WebSocket, AppleScript) on the Mac, and React on the phone.

## Run it

Needs macOS, [uv](https://docs.astral.sh/uv/) and Node.js.

```sh
cd phone && npm install && npm run build
cd ../server && uv run main.py
```

Scan the QR code with the phone. macOS asks for permission to control Spotify the first time.
The WhatsApp unread count, Lock and media keys need Accessibility permission. Screenshots need Screen Recording.
Both are under System Settings > Privacy & Security.

## Start at login

```sh
uv run main.py --install      # start now and at every login
uv run main.py --uninstall    # undo it
uv run main.py --qr           # show the pairing code again
```

Add `--by-name` to pair using the Mac's name instead of its Wi-Fi address, so a new address doesn't break pairing.
This needs a phone that can look up `.local` names.

## Choose your apps and chats

Copy `server/config.example.json` to `server/config.json`, edit it, and restart.
Use full phone numbers with the country code. Git ignores this file, so numbers stay private.

## Security

- Phones must know a secret token, shared by QR code. Run `uv run main.py --reset` to unpair them all.
- Phones can only run actions on a fixed list. They can't send commands or scripts.
- Traffic isn't encrypted, so use it on a home network, not public Wi-Fi.

## Develop

```sh
cd server && uv run pytest      # tests
cd phone && npm run dev         # live-reloading screen, with the server also running
```

[How it works](docs/HOW_IT_WORKS.md) explains the design in detail.
