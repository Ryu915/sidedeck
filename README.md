# Sidedeck

Turns a spare phone into a control panel for a Mac: Spotify controls, WhatsApp notifications and app launchers, over home Wi-Fi.

It controls the apps already open on the Mac, so it needs no Spotify Premium, API keys or cloud service.
Not affiliated with Spotify or WhatsApp.

## Features

- Play, pause, skip, seek, shuffle and repeat for the Spotify desktop app
- Restart Spotify and carry on from the same place
- Live song title, artist and cover
- Mac volume, mute, lock, screen off, screenshots and screen recording
- Tap an app icon again to move through its windows, across Chrome profiles too
- Push the Mac's cursor past the screen edge to use it on the phone
- Media keys for other apps, such as YouTube in a browser
- Live CPU, chip temperature, memory, storage, battery and network figures
- Read whole WhatsApp notifications, clear them one by one, and see the unread count
- Keeps the phone's screen on
- Choose apps, icon size, colours and panels from a settings page on the Mac
- Open chosen Mac apps with one tap
- Pair by QR code, and reconnect automatically

## Built with

Python (FastAPI, WebSocket, AppleScript) on the Mac, and React on the phone.

## Mac app

```sh
./mac/build.sh
```

Then drag `mac/dist/Sidedeck.app` to Applications. It lives in the menu bar, and its window has a live preview,
the pairing code, permissions and every setting.

The app isn't signed with an Apple developer certificate, so macOS treats each new build as a different app.
After rebuilding, remove Sidedeck from the permission lists and add it again.

## Run it from Terminal

Needs macOS, [uv](https://docs.astral.sh/uv/) and Node.js.

```sh
cd phone && npm install && npm run build
cd ../server && uv run main.py
```

Scan the QR code with the phone. macOS asks for permission to control Spotify the first time.
Some features need permission under System Settings > Privacy & Security:

| Permission | Used for |
|---|---|
| Accessibility | Unread count, Lock, media keys, window switching and the cursor |
| Screen Recording | Screenshots and recordings |
| Full Disk Access | WhatsApp notifications |

Full Disk Access is broad: it applies to everything run from the program you give it to. Skip it if you don't need messages.

## Start at login

```sh
uv run main.py --install      # start now and at every login
uv run main.py --uninstall    # undo it
uv run main.py --qr           # show the pairing code again
```

Add `--by-name` to pair using the Mac's name instead of its Wi-Fi address, so a new address doesn't break pairing.
This needs a phone that can look up `.local` names.

## Settings

Open the Mac app's window, or http://127.0.0.1:8000/settings on the Mac. Changes appear on the phone straight away.
They're saved in `~/Library/Application Support/Sidedeck`, outside the project.

## Security

- Phones must know a secret token, shared by QR code. Run `uv run main.py --reset` to unpair them all.
- Phones can only run actions on a fixed list. They can't send commands or scripts.
- Settings can only be changed from the Mac itself.
- Traffic, including message text, isn't encrypted, so use it on a home network, not public Wi-Fi.

## Develop

```sh
cd server && uv run pytest      # tests
cd phone && npm run dev         # live-reloading screen, with the server also running
```

[How it works](docs/HOW_IT_WORKS.md) explains the design in detail.
