"""Sidedeck server: connects a paired phone to the plug-ins."""

import argparse
import asyncio
import os
import socket
import sys
from contextlib import asynccontextmanager

import uvicorn
from fastapi import Body, Depends, FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

import autostart
import permissions
from config import PHONE_APP, Settings, installed_apps
from mac import MacError
from pairing import get_token, is_valid, print_qr, qr_svg, reset_token
from plugins.base import Plugin
from plugins.cursor import Cursor
from plugins.desktops import Desktops
from plugins.keyboard import Keyboard
from plugins.launcher import Launcher
from plugins.look import Look
from plugins.media import Media
from plugins.notes import Notes
from plugins.spotify import Spotify
from plugins.stats import Stats
from plugins.system import System
from plugins.whatsapp import WhatsApp

PORT = int(os.environ.get("SIDEDECK_PORT", 8000))
CURSOR_GAP = 0.012  # seconds between cursor updates
SERVER_OPTIONS = {
    "host": "0.0.0.0",
    "port": PORT,
    "log_level": "warning",
    "ws_per_message_deflate": False,  # messages are tiny, so compressing them only adds delay
    "timeout_graceful_shutdown": 3,
}
NOT_PAIRED = 4401  # our own close code; 4000-4999 is reserved for apps


def mac_only(request: Request) -> None:
    """Allow settings to be changed only from a browser on this Mac.

    The address check blocks other devices. The Host check blocks a trick called
    DNS rebinding, where a website makes its own name point at your computer.
    """
    local = request.client and request.client.host == "127.0.0.1"
    if not local or request.headers.get("host") != f"127.0.0.1:{PORT}":
        raise HTTPException(403, f"Open http://127.0.0.1:{PORT}/settings on your Mac")


def create_app(plugins: list[Plugin], token: str, settings: Settings | None = None) -> FastAPI:
    by_name = {p.name: p for p in plugins}
    phones: set[WebSocket] = set()  # every phone that has passed pairing

    async def read_state(plugin: Plugin) -> dict:
        # AppleScript blocks, so it runs in a thread. Otherwise one slow
        # script would freeze the server for everyone.
        try:
            state = await asyncio.to_thread(plugin.state)
        except MacError as error:
            state = {"error": str(error)}
        return {"type": "state", "app": plugin.name, "state": state}

    async def broadcast(plugin: Plugin) -> None:
        message = await read_state(plugin)
        for phone in list(phones):
            try:
                await phone.send_json(message)
            except (RuntimeError, WebSocketDisconnect):
                leave(phone)  # it left while we were sending

    def leave(phone: WebSocket) -> None:
        was_connected = phone in phones
        phones.discard(phone)
        if was_connected and not phones:
            for plugin in plugins:
                plugin.phone_left()

    async def deliver(queue: asyncio.Queue) -> None:
        """Send messages that plug-ins push at any moment, such as cursor moves."""
        while True:
            messages = [await queue.get()]
            while not queue.empty():
                messages.append(queue.get_nowait())
            for i, message in enumerate(messages):
                # If a newer position is already waiting, skip this one.
                if "x" in message and i + 1 < len(messages) and "x" in messages[i + 1]:
                    continue
                for phone in list(phones):
                    try:
                        await phone.send_json(message)
                    except (RuntimeError, WebSocketDisconnect):
                        leave(phone)
            # A mouse can report 1000 times a second, but a screen draws about 60.
            # Sending every report would queue up on Wi-Fi, and a queue feels like lag.
            await asyncio.sleep(CURSOR_GAP)

    async def keep_updating(plugin: Plugin) -> None:
        while True:
            if phones:  # do nothing while no phone is connected
                await broadcast(plugin)
            await asyncio.sleep(plugin.interval)

    async def run_action(phone: WebSocket, message: dict) -> None:
        plugin = by_name.get(str(message.get("app")))
        action = plugin and plugin.actions.get(str(message.get("action")))
        if not action:
            await phone.send_json({"type": "error", "message": "Unknown action"})
            return
        try:
            notice = await asyncio.to_thread(action, message.get("value"))
            if notice:
                await phone.send_json({"type": "notice", "message": notice})
        except (MacError, ValueError, TypeError) as error:
            await phone.send_json({"type": "error", "message": str(error)})
        await broadcast(plugin)  # show the result without waiting for the next update

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue = asyncio.Queue()
        tasks = [asyncio.create_task(keep_updating(p)) for p in plugins]
        tasks.append(asyncio.create_task(deliver(queue)))
        for plugin in plugins:
            # Plug-ins may push from another thread, and asyncio isn't thread-safe.
            # call_soon_threadsafe is the official way to hand something over.
            plugin.start(lambda message: loop.call_soon_threadsafe(queue.put_nowait, message))
        yield
        for task in tasks:
            task.cancel()
        for plugin in plugins:
            await asyncio.to_thread(plugin.stop)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.websocket("/ws")
    async def connect(phone: WebSocket) -> None:
        await phone.accept()
        try:
            # The first message must be the token, and it must arrive quickly.
            hello = await asyncio.wait_for(phone.receive_json(), timeout=5)
            if not isinstance(hello, dict) or not is_valid(hello.get("token"), token):
                await phone.close(NOT_PAIRED)
                return
            for plugin in plugins:
                await phone.send_json(await read_state(plugin))
            phones.add(phone)
            while True:
                message = await phone.receive_json()
                if isinstance(message, dict):
                    await run_action(phone, message)
        except (WebSocketDisconnect, RuntimeError):
            pass  # the phone left, which is normal
        except (TimeoutError, ValueError):
            await phone.close(1008)  # too slow, or not JSON
        finally:
            leave(phone)

    def paired(request: Request) -> None:
        """Allow only a paired phone. It sends its token in a header, so it never sits in an address."""
        header = request.headers.get("authorization", "")
        if not is_valid(header.removeprefix("Bearer "), token):
            raise HTTPException(401)

    @app.get("/desktops/{space_id}.jpg", dependencies=[Depends(paired)])
    def desktop_picture(space_id: int) -> Response:
        desktops = by_name.get("desktops")
        picture = desktops.picture(space_id) if desktops else None
        if not picture:
            raise HTTPException(404)
        # Pictures show what's on your screen, so the phone mustn't keep them.
        return Response(picture, media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    @app.get("/icons/{name}")
    def icon(name: str) -> FileResponse:
        launcher = by_name.get("launcher")
        path = launcher.icon(name) if launcher else None
        if not path:
            raise HTTPException(404)
        return FileResponse(path)

    if settings:
        @app.get("/preview", dependencies=[Depends(mac_only)])
        @app.get("/settings", dependencies=[Depends(mac_only)])
        def settings_page() -> FileResponse:
            return FileResponse(PHONE_APP / "index.html")

        @app.get("/api/settings", dependencies=[Depends(mac_only)])
        def read_settings() -> dict:
            return {"settings": settings.values, "installed": installed_apps()}

        # Browsers won't let another website send a PUT here without permission,
        # and this server never gives it. That stops cross-site requests.
        @app.put("/api/settings", dependencies=[Depends(mac_only)])
        async def save_settings(new: dict = Body()) -> dict:
            try:
                settings.save(new)
            except ValueError as error:
                raise HTTPException(422, str(error))
            if "look" in by_name:
                await broadcast(by_name["look"])  # phones update straight away
            return settings.values

        @app.get("/api/pairing.svg", dependencies=[Depends(mac_only)])
        def pairing_code(by_name: bool = False) -> Response:
            return Response(qr_svg(PORT, by_name), media_type="image/svg+xml",
                            headers={"Cache-Control": "no-store"})

        if notes := by_name.get("notes"):
            # The key goes in but never comes back out, not even to this page.
            @app.get("/api/notion", dependencies=[Depends(mac_only)])
            def notion_status() -> dict:
                return notes.status()

            @app.put("/api/notion", dependencies=[Depends(mac_only)])
            async def connect_notion(new: dict = Body()) -> dict:
                try:
                    await asyncio.to_thread(notes.connect, new.get("key"), new.get("page"))
                except (MacError, ValueError) as error:
                    raise HTTPException(422, str(error))
                await broadcast(notes)
                return notes.status()

            @app.delete("/api/notion", dependencies=[Depends(mac_only)])
            async def disconnect_notion() -> dict:
                notes.disconnect()
                await broadcast(notes)
                return notes.status()

        @app.get("/api/permissions", dependencies=[Depends(mac_only)])
        def read_permissions() -> dict:
            return permissions.status()

        @app.put("/api/permissions/{name}", dependencies=[Depends(mac_only)])
        def open_permission(name: str) -> dict:
            if name not in permissions.PAGES:
                raise HTTPException(404)
            permissions.open_page(name)
            return {}

        @app.get("/api/desktops", dependencies=[Depends(mac_only)])
        def list_desktops() -> list[dict]:
            """For naming desktops in settings."""
            desktops = by_name.get("desktops")
            try:
                return desktops.read() if desktops else []
            except MacError as error:
                raise HTTPException(503, str(error))

        @app.get("/api/icon/{name}", dependencies=[Depends(mac_only)])
        def any_icon(name: str) -> FileResponse:
            path = Launcher.make_icon(name) if name in installed_apps() else None
            if not path:
                raise HTTPException(404)
            return FileResponse(path)

    if PHONE_APP.exists():  # the built React app; must come after the routes above
        app.mount("/", StaticFiles(directory=PHONE_APP, html=True))
    return app


def make_plugins(settings: Settings) -> list[Plugin]:
    return [
        Look(settings),
        Spotify(settings),
        System(),
        Media(),
        Stats(),
        WhatsApp(),
        Launcher(settings),
        Cursor(settings),
        Desktops(settings),
        Notes(),
        Keyboard(),
    ]


def already_running() -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", PORT)) == 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Control this Mac from your phone")
    parser.add_argument("--qr", action="store_true", help="show the pairing code, then exit")
    parser.add_argument("--by-name", action="store_true",
                        help="pair using the Mac's name, which survives Wi-Fi address changes")
    parser.add_argument("--reset", action="store_true", help="unpair every phone")
    parser.add_argument("--install", action="store_true", help="start automatically at login")
    parser.add_argument("--uninstall", action="store_true", help="stop starting at login")
    args = parser.parse_args()

    if args.uninstall:
        autostart.uninstall()
        print("Sidedeck won't start at login any more.")
        return
    if args.reset:
        reset_token()
        get_token()
        autostart.restart_if_installed()  # the running copy still has the old token
    if args.install:
        if already_running() and not autostart.PLIST.exists():
            sys.exit("Stop the running Sidedeck first (Ctrl+C in its window), then try again.")
        autostart.install()
        print("Sidedeck is running, and will start whenever you log in.\n")
    if args.qr or args.install:
        print_qr(PORT, args.by_name)
        return
    if already_running():
        if args.reset:
            print("Phones unpaired. If Sidedeck is open in another window, restart it there.\n")
            print_qr(PORT, args.by_name)
            return
        sys.exit("Sidedeck is already running. To show the pairing code, add --qr")

    settings = Settings()
    if sys.stdout.isatty():  # in the background, the code would leak the token into a log
        print_qr(PORT, args.by_name)
        print(f"Choose apps and colours: http://127.0.0.1:{PORT}/settings\n")
    uvicorn.run(create_app(make_plugins(settings), get_token(), settings), **SERVER_OPTIONS)


if __name__ == "__main__":
    main()
