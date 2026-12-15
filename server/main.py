"""Sidedeck server: connects a paired phone to the plug-ins."""

import argparse
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from config import load_config
from mac import MacError
from pairing import get_token, is_valid, print_qr, reset_token
from plugins.base import Plugin
from plugins.launcher import Launcher
from plugins.media import Media
from plugins.spotify import Spotify
from plugins.stats import Stats
from plugins.system import System
from plugins.whatsapp import WhatsApp

PORT = 8000
PHONE_APP = Path(__file__).parent.parent / "phone" / "dist"
NOT_PAIRED = 4401  # our own close code; 4000-4999 is reserved for apps


def create_app(plugins: list[Plugin], token: str) -> FastAPI:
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
                phones.discard(phone)  # it left while we were sending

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
        tasks = [asyncio.create_task(keep_updating(p)) for p in plugins]
        yield
        for task in tasks:
            task.cancel()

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
            phones.discard(phone)

    @app.get("/icons/{name}")
    def icon(name: str) -> FileResponse:
        launcher = by_name.get("launcher")
        path = launcher.icon(name) if launcher else None
        if not path:
            raise HTTPException(404)
        return FileResponse(path)

    if PHONE_APP.exists():  # the built React app; must come after the routes above
        app.mount("/", StaticFiles(directory=PHONE_APP, html=True))
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Control this Mac from your phone")
    parser.add_argument("--reset", action="store_true", help="unpair every phone")
    if parser.parse_args().reset:
        reset_token()

    config = load_config()
    plugins = [
        Spotify(),
        System(),
        Media(),
        Stats(),
        WhatsApp(config["chats"]),
        Launcher(config["apps"]),
    ]
    print_qr(PORT)
    uvicorn.run(create_app(plugins, get_token()), host="0.0.0.0", port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
