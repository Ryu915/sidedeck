# How Sidedeck works

## In one minute

Sidedeck has a Python server on the Mac and a React page on the phone. They keep one WebSocket open.
When you tap Next, the phone sends a small JSON message. The server checks it against a list of allowed
actions, runs a line of AppleScript that tells Spotify to skip, then sends the new song back.

```
phone (React)  <-- WebSocket over Wi-Fi -->  main.py  -->  plug-in  -->  mac.py  -->  Spotify
```

## Read the code in this order

1. `server/mac.py`: runs AppleScript and opens apps. The only file that touches macOS.
2. `server/plugins/base.py`: what every plug-in has.
3. `server/plugins/spotify.py`: a full example of a plug-in.
4. `server/main.py`: connections, pairing check and updates.
5. `phone/src/useRemote.js`: the phone's side of the connection.
6. `phone/src/panels/Spotify.jsx`: turns state into a screen.

## The messages

| Direction | Message | Meaning |
|---|---|---|
| Phone to Mac | `{"token": "..."}` | Always first: proves the phone is paired |
| Phone to Mac | `{"app": "spotify", "action": "volume", "value": 40}` | Do this |
| Mac to phone | `{"type": "state", "app": "spotify", "state": {...}}` | Show this |
| Mac to phone | `{"type": "key", "key": "text", "text": "a"}` | Type this in the open note |
| Mac to phone | `{"type": "error", "message": "..."}` | That didn't work |
| Mac to phone | `{"type": "notice", "message": "..."}` | Confirmation, such as "screenshot saved" |

## Why it's built this way

**Why a WebSocket and not normal HTTP requests?**
With HTTP, only the phone can start a conversation, so it would have to keep asking "has the song changed?".
A WebSocket stays open and lets the Mac send updates whenever it wants.

**Why AppleScript and not Spotify's Web API?**
The Web API needs a developer app owned by a Premium member. The desktop app has its own AppleScript commands,
which work on any account. The cost is that AppleScript can't list playlists or like songs.

**Why does the server check Spotify every second?**
Spotify's AppleScript has no way to notify us of changes, so the server asks. This is called polling.
It stops when no phone is connected. The regular updates also tell the phone the connection is alive.

**Why does the progress bar move smoothly?**
The phone notes when each update arrived and adds the time passed since then. See `usePosition`.

**What does `async` do here, and why `asyncio.to_thread`?**
One thread handles every connection by switching between them whenever one is waiting. AppleScript blocks,
meaning nothing else could run until it finished. `to_thread` moves it to another thread so the server stays responsive.

**Why plug-ins?**
`main.py` knows nothing about Spotify. It only uses a plug-in's `name`, `interval`, `actions` and `state()`.
A new app is a new file plus one line in `main()`. Existing code doesn't change.

**Why doesn't the phone update its buttons immediately?**
The Mac holds the true state. If the phone guessed and the action failed, it would show something false.
The server sends fresh state right after each action, so the delay is short.

**How does it start at login?**
`--install` writes a small settings file to `~/Library/LaunchAgents`. macOS's service manager, launchd, reads it,
starts the server at login and restarts it after a crash. The QR code is never printed there, because the log would then contain the token.

**How can the phone find the Mac after its address changes?**
Macs announce a name ending in `.local` on the network, using a system called mDNS or Bonjour. `--by-name` puts that name in the QR code.

**How are CPU and network speed measured?**
Both compare two readings. Network speed is bytes now, minus bytes last time, divided by the seconds in between.

**How do WhatsApp messages get to the phone?**
WhatsApp has no interface for other programs, but macOS saves recent notifications in a SQLite database.
`whatsapp.py` reads WhatsApp's rows from it. Each row holds a property list, Apple's version of JSON, with the sender and text.
The limits: Apple doesn't document this database, so an update could change it, and it only has messages that produced a notification.

**How do settings reach the phone without a restart?**
The plug-ins share one `Settings` object. Saving replaces its values, then the server broadcasts the new state to every phone.

**How do the screens work?**
Settings hold a list of screens, each with a name, apps and panels. The phone draws them side by side and lets the browser do the
swiping, with CSS scroll snapping, so it feels like any other phone app. Sliders opt out, so dragging one never changes screen.
Settings from before screens existed become the first screen. See `upgrade` in `config.py`.

**How does the cursor get onto the phone?**
Pushing 100 points past the screen edge starts it. `cursor.py` then blocks mouse events from reaching the Mac and sends
positions to the phone, which draws a dot and turns clicks into taps. `crossing.py` holds the arithmetic, kept separate
from the macOS code so it can be tested anywhere. If the last phone disconnects, the cursor goes straight back to the Mac.

**How do notes reach Notion?**
The phone sends the text to the Mac as you type. `notes.py` saves a draft on disk straight away, then sends it to Notion after a
1.5 second pause, or every 10 seconds if you don't pause. If Notion can't be reached, the draft waits and is sent later.
Before each save it reads the page again. If the page also changed in Notion, yours is saved as a separate copy.

**Why are some notes read-only?**
Saving replaces the whole page, so anything the text box can't show would be lost. `is_plain` in `notion.py` looks for tags, tables,
images and sums, and refuses to edit if it finds any.

**How does the Mac's keyboard type on the phone?**
`keyboard.py` takes key presses before the Mac sees them, like the cursor does with the mouse, and `macKeys.js` acts them out in the
note. The phone must ask again every 2 seconds. If it goes quiet for 5, the Mac takes its keyboard back, so a lost connection can't
leave you unable to type. `typing_keys.py` decides what each key means, and is separate so it can be tested anywhere.
Accents typed with two key presses, and keyboards that compose characters, such as Hindi or Japanese, aren't supported.

**How can another thread send messages safely?**
Mouse events arrive on their own thread, but asyncio objects aren't thread-safe. `call_soon_threadsafe` hands each message
to the main loop, which puts it in a queue. If several positions are waiting, only the newest is sent, so it never lags behind.

**How does tapping an icon cycle through windows?**
`windows.py` asks whether the app is in front. If not, it opens it. If it is, it reads the app's Window menu through
Accessibility, finds the ticked window, and clicks the one after it. It expects English, because it finds the menu by name.

**How does the Desktops panel work?**
macOS calls desktops "spaces", and offers apps no way to list them. `desktops.py` uses the functions Mission Control uses,
through `ctypes`: one lists each display's spaces in order, another says which space each window is on. A picture of a desktop
is its windows drawn together where they sit, shrunk to a small JPEG. The phone fetches pictures from `/desktops/<id>.jpg` with its
token in a header, and only when a picture changes. Tapping a desktop presses its "Switch to Desktop N" shortcut if that's turned
on, or Control and an arrow once per desktop in between. Names are saved against each desktop's own id, so they follow it when
you rearrange desktops. Like the temperature, these functions aren't documented, so an update could change them.

**Where does the temperature come from?**
Sensors on the chip, averaged. `temperature.py` uses `ctypes` to call C functions in macOS. They aren't documented by Apple,
so if an update removes them, the reading is hidden and everything else carries on.

**How does the Mac app work?**
`mac_app.py` runs the same server on a second thread. The main thread shows the menu bar icon and a window, because macOS
requires that. The window is a small web view showing the settings page, so there's only one version of it to maintain.
PyObjC lets Python use Apple's own classes, and PyInstaller packs Python and the project into one app.

**What makes the cursor feel smooth?**
The server sends at most about 80 positions a second and skips outdated ones, so nothing queues up on Wi-Fi.
The phone draws once per screen refresh and glides towards the newest position. Delay from the Wi-Fi itself remains.

**How does the phone's screen stay on?**
The Wake Lock API does this, but only on HTTPS pages. On plain HTTP, `KeepAwake.jsx` plays a silent black video instead.

**How are messages cleared?**
The phone sends a notification's number, and the server adds it to a list of hidden ones. Only numbers are saved, never message text.

**How is the glass drawn?**
Only with CSS. Nothing sits behind the panels to blur, so gradients imitate light inside the pane and along its rim.

## Security

- **Pairing:** the server creates a random 32-byte token. The QR code puts it after `#` in the address, a part browsers never send to servers.
- **Allowlist:** the phone sends an action's name, and the server looks it up in a dictionary. Unknown names are refused.
- **No injection:** numbers are checked and limited. Commands run as lists of arguments, without a shell.
- **Settings:** `mac_only` in `main.py` accepts requests only from this Mac, and checks the Host header to stop DNS rebinding.
- **Messages:** the query asks for WhatsApp's entries only, opens the database read-only, and stores nothing.
- **Notion key:** it can be set from the Mac's settings page but never read back, and is sent only to Notion.
- **Keyboard:** keys go to the phone only while a note has focus there, and Esc always ends it. The phone can set the Mac's clipboard only just after you press Command-C.
- **Known weakness:** traffic uses plain HTTP, so someone on the same Wi-Fi could read the token, messages and notes. HTTPS would fix that.

## When things go wrong

- **Wi-Fi drops:** after 12 seconds without an update, the phone reconnects. It waits 1, 2, 4, 8, then 10 seconds between tries. This is called exponential backoff.
- **AppleScript hangs:** it's stopped after 5 seconds and the phone shows a message.
- **Wrong token:** the server closes with code 4401, and the phone returns to the pairing screen.

## Add an app yourself

1. Create `server/plugins/music.py`:

   ```python
   from mac import run_applescript
   from plugins.base import Plugin

   class Music(Plugin):
       name = "music"

       def __init__(self):
           super().__init__()
           self.actions = {"playpause": lambda _: run_applescript('tell application "Music" to playpause')}
   ```
2. Import it in `main.py` and add `Music()` to the `plugins` list.
3. Create `phone/src/panels/Music.jsx` with a button that calls `send('music', 'playpause')`, and show it in `App.jsx`.

To only open an app, you don't need a plug-in. Add it on the settings page.

## Practise explaining it

1. What happens, file by file, between tapping Next and seeing the new song?
2. What would break if `asyncio.to_thread` were removed?
3. What stops a paired phone from opening Terminal?
4. Two phones are connected and one pauses the music. How does the other find out?
5. What would you improve next, and why?
