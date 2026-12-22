# Sidedeck

Turns a spare phone into a control panel for a Mac: Spotify controls, WhatsApp notifications, Notion notes and app launchers, over home Wi-Fi.

It controls the apps already open on the Mac, so it needs no Spotify Premium, API keys or cloud service. Only notes are different: they use your own Notion connection.
Not affiliated with Spotify, WhatsApp or Notion.

![Sidedeck on a phone held sideways, showing app icons, messages, Mac controls and the Spotify player](docs/screenshot.png)

The messages and song shown are made up.

## Features

- Several screens you swipe between, each with its own quick apps and panels
- Notes kept in Notion, typed on the phone with the Mac's keyboard
- Play, pause, skip, seek, shuffle and repeat for the Spotify desktop app
- Restart Spotify and carry on from the same place, or have it restart by itself when an ad plays
- Live song title, artist and cover
- Mac volume, mute, lock, screen off, screenshots and screen recording
- Tap an app icon again to move through its windows, across Chrome profiles too
- See your desktops, with a picture of each and your own names for them, and tap one to go there
- Push the Mac's cursor past the screen edge to use it on the phone
- Media keys for other apps, such as YouTube in a browser
- Live CPU, chip temperature, memory, storage, battery and network figures
- Read whole WhatsApp notifications, clear them one by one, and see the unread count
- Keeps the phone's screen on
- Set up screens, apps, panels, icon and note text sizes, and colours from a settings page on the Mac
- Open chosen Mac apps with one tap
- Pair by QR code, and reconnect automatically

## Built with

Python (FastAPI, WebSocket, AppleScript) on the Mac, and React on the phone.

## Install

You need:

- A Mac. It's been tested only on Apple silicon; the temperature reading may be missing on Intel Macs.
- A phone with a modern browser, on the same Wi-Fi. It's designed for Android, held sideways.
- [uv](https://docs.astral.sh/uv/), which installs Python 3.13 for you, and [Node.js](https://nodejs.org) 22 or newer.
  With [Homebrew](https://brew.sh): `brew install uv node`
- The Spotify and WhatsApp desktop apps, for those two panels.

### 1. Build and open the Mac app

```sh
git clone https://github.com/Ryu915/sidedeck.git
cd sidedeck
./mac/build.sh --install
```

This puts Sidedeck in Applications and opens it. It shows in the Dock and the menu bar. Closing its window keeps it running; quit it from either.
Its window has a live preview, the pairing code, permissions and every setting.

### 2. Allow permissions

Click **Turn on** beside each one in Sidedeck's window, then quit and reopen Sidedeck.
If it isn't in the list macOS shows, click **+** and choose it from Applications.

| Permission | Used for |
|---|---|
| Accessibility | Unread count, lock, media keys, window and desktop switching, the cursor and typing notes |
| Screen Recording | Screenshots, recordings and desktop pictures |
| Full Disk Access | WhatsApp notifications |

Each is optional, and only its own features stop working without it. Full Disk Access is broad, so skip it if you
don't need messages. macOS also asks before Sidedeck first controls Spotify or uses the local network.

### 3. Pair the phone

Scan the code under **Pair a phone** with the phone's camera. Tap the page once, so the screen can stay on.

### 4. Connect Notion, if you want notes

Follow the steps under **Notion** in Sidedeck's window, then switch on the **Notion** panel for a screen. Notion's free plan is enough.

Tap **+** for a new note, or open one and tap its text. Your Mac's keyboard then types on the phone, until you press Esc,
switch app or click something on the Mac. The first line is the title, shown at the top. Notes with tables, images or other special content are
read-only, so that Sidedeck can't damage them.

### Updating

```sh
git pull
./mac/build.sh --install
```

The app isn't signed with an Apple developer certificate, so macOS treats each build as a new app.
Remove Sidedeck from the three permission lists and add it again.

## Run it from Terminal instead

Useful while changing the code. Quit the Mac app first, because only one copy can run at a time.

```sh
cd phone && npm install && npm run build
cd ../server && uv run main.py
```

Permissions then belong to your terminal app, and Full Disk Access would apply to everything you run in it.

| Option | What it does |
|---|---|
| `--qr` | Show the pairing code again |
| `--by-name` | Pair using the Mac's name, so a new Wi-Fi address doesn't break pairing |
| `--reset` | Unpair every phone |
| `--install`, `--uninstall` | Start at login, or stop doing so |

## If something doesn't work

| Problem | Try |
|---|---|
| The phone can't connect | Check both are on the same Wi-Fi, not a guest network, and that the Mac's firewall allows Sidedeck |
| It stopped connecting after a while | The Mac's address may have changed. Scan the code again, or pair using the Mac's name |
| Permissions are on but features fail | Remove Sidedeck from the list, add it again, then reopen it |
| A note can't be edited | It has something a text box can't show. Tap the arrow to open it in Notion |
| "Sidedeck is already running" | Quit the other copy, in the menu bar or Terminal |
| The phone's screen turns off | Tap the page once, and turn off battery saver |

## Settings

Open the Mac app's window, or http://127.0.0.1:8000/settings on the Mac. Changes appear on the phone straight away.
They're saved in `~/Library/Application Support/Sidedeck`, outside the project.

## Security

- Phones must know a secret token, shared by QR code. Run `uv run main.py --reset` to unpair them all.
- Phones can only run actions on a fixed list. They can't send commands or scripts.
- Settings can only be changed from the Mac itself.
- Your Notion key stays on the Mac, in a file only your user can read, and is sent only to Notion.
- Traffic, including messages, notes and what you type in them, isn't encrypted, so use it on a home network, not public Wi-Fi.

## Develop

```sh
cd server && uv run pytest      # tests
cd phone && npm run dev         # live-reloading screen, with the server also running
```

Each change gets its own branch, such as `feat/…`, `fix/…` or `docs/…`, and a pull request into `main`.
GitHub runs the tests and builds the phone page on each one. Commit messages follow
[Conventional Commits](https://www.conventionalcommits.org).

| Folder | Contents |
|---|---|
| `server/` | The Python server, with one file per feature in `plugins/` |
| `phone/` | The React page, with one file per panel in `src/panels/` |
| `mac/` | What's needed to build the Mac app |
| `docs/` | How it all works |

[How it works](docs/HOW_IT_WORKS.md) explains the design in detail.
