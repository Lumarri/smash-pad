from __future__ import annotations

import argparse
import asyncio
from collections import deque
import contextlib
import io
import ipaddress
import json
import os
from pathlib import Path
import secrets
import socket
import time
import webbrowser

from aiohttp import web, WSMsgType
import qrcode
import qrcode.image.svg

from input_bridge import KEYS, WindowsInput
from cemu_profiles import cemu_directory, install_profiles
from dolphin_profiles import dolphin_directory, install_profiles as install_dolphin_profiles

ROOT = Path(__file__).resolve().parent
STATE_KEY = web.AppKey("state", object)
DEADMAN_SECONDS = 0.9
EMULATORS = {"cemu": "Cemu", "dolphin": "Dolphin"}


def emulator_profiles():
    choices = {}
    for emulator, label in EMULATORS.items():
        try:
            path = (cemu_directory() / "controllerProfiles" if emulator == "cemu"
                    else dolphin_directory() / "Config/Profiles/GCPad")
            choices[emulator] = {"label": label, "profilesPath": str(path)}
        except (OSError, RuntimeError) as exc:
            choices[emulator] = {"label": label, "profilesPath": "", "error": str(exc)}
    return choices


def saved_emulator() -> str:
    try:
        selected = json.loads((ROOT / '.runtime/settings.json').read_text(encoding='utf-8')).get('emulator')
        if selected in EMULATORS:
            return selected
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    return 'cemu'


def save_emulator(selected: str):
    path = ROOT / '.runtime/settings.json'
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({'emulator': selected}), encoding='utf-8')


def lan_addresses() -> list[str]:
    addresses = []
    # Prefer the interface used for the default route; UDP connect sends no packet.
    with contextlib.suppress(OSError):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("1.1.1.1", 80))
            addresses.append(sock.getsockname()[0])
    with contextlib.suppress(OSError):
        addresses.extend(socket.gethostbyname_ex(socket.gethostname())[2])
    return list(dict.fromkeys(ip for ip in addresses
                             if ipaddress.ip_address(ip).is_private
                             and not ip.startswith(("127.", "169.254."))))


class State:
    def __init__(self, sink, token: str, port: int, addresses: list[str], emulator: str = "cemu", persist_settings=False):
        self.sink = sink
        self.token = token
        self.pair_code = f"{secrets.randbelow(1000000):06d}"
        self.pair_attempts = deque(maxlen=20)
        self.port = port
        self.addresses = addresses
        self.socket = None
        self.client_name = ""
        self.requested: set[str] = set()
        self.last_seen = 0.0
        self.mode = "game"
        self.sequence = -1
        self.events = 0
        self.last_error = ""
        self.task = None
        self.stop = asyncio.Event()
        self.emulator = emulator
        self.persist_settings = persist_settings
        self.sink.set_emulator(emulator)

    def reconcile(self):
        fresh = self.socket is not None and time.monotonic() - self.last_seen < DEADMAN_SECONDS
        allowed, _ = self.sink.foreground()
        target = self.requested if fresh and allowed and self.mode == "game" else set()
        try:
            self.sink.apply(target)
            self.last_error = ""
        except OSError as exc:
            self.last_error = str(exc)
            with contextlib.suppress(OSError):
                self.sink.release()

    def snapshot(self):
        allowed, _ = self.sink.foreground()
        fresh = self.socket is not None and time.monotonic() - self.last_seen < DEADMAN_SECONDS
        return {
            "connected": self.socket is not None,
            "fresh": fresh,
            "client": self.client_name,
            "mode": self.mode,
            "emulator": self.emulator,
            "emulatorFocused": allowed,
            "active": bool(fresh and allowed and self.mode == "game" and not self.last_error),
            "buttons": sorted(self.requested) if fresh else [],
            "injected": sorted(self.sink.held),
            "events": self.events,
            "error": self.last_error,
        }


def authenticated(request: web.Request) -> State:
    state = request.app[STATE_KEY]
    key = request.headers.get("Authorization", "").removeprefix("Bearer ")
    if request.path == "/ws":
        key = request.query.get("key", "")
    if not secrets.compare_digest(key, state.token):
        raise web.HTTPUnauthorized(text="Vuelve a escanear el QR de la PC.")
    return state


def local_only(request: web.Request):
    try:
        if not ipaddress.ip_address(request.remote or "").is_loopback:
            raise ValueError
    except ValueError:
        raise web.HTTPForbidden(text="Este panel se abre solamente en la PC.")


@web.middleware
async def local_origin(request, handler):
    state = request.app[STATE_KEY]
    hosts = {"127.0.0.1", "localhost", *state.addresses}
    if request.host not in {f"{host}:{state.port}" for host in hosts}:
        raise web.HTTPForbidden(text="Dirección no válida.")
    origin = request.headers.get("Origin")
    if origin and origin != f"http://{request.host}":
        raise web.HTTPForbidden(text="Origen no válido.")
    response = await handler(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
    return response


async def index(request):
    if request.path == "/":
        local_only(request)
    return web.FileResponse(ROOT / "web" / ("dashboard.html" if request.path == "/" else "pad.html"))


async def bootstrap(request):
    local_only(request)
    state = request.app[STATE_KEY]
    urls = [f"http://{ip}:{state.port}/pad#{state.token}" for ip in state.addresses]
    choices = emulator_profiles()
    return web.json_response({"token": state.token, "urls": urls, "pairCode": state.pair_code,
                              "apkReady": (ROOT / "releases/SmashPad-Android.apk").is_file(),
                              "emulator": state.emulator, "emulators": choices,
                              "profilesPath": choices[state.emulator]["profilesPath"]})


async def pair_android(request):
    state = request.app[STATE_KEY]
    now = time.monotonic()
    while state.pair_attempts and now - state.pair_attempts[0] > 60:
        state.pair_attempts.popleft()
    if len(state.pair_attempts) >= 10:
        return web.json_response({"message": "Demasiados intentos. Espera un minuto."}, status=429)
    state.pair_attempts.append(now)
    try:
        body = await request.json()
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Código no válido.")
    code = body.get("code") if isinstance(body, dict) else None
    if not isinstance(code, str) or len(code) != 6 or not code.isascii() or not code.isdigit():
        return web.json_response({"message": "Escribe los seis dígitos del panel de la PC."}, status=400)
    if not secrets.compare_digest(code, state.pair_code):
        return web.json_response({"message": "El código no coincide. Revisa el panel de la PC."}, status=401)
    return web.json_response({"token": state.token, "name": "Smash Pad", "version": 1})


async def download_android(request):
    apk = ROOT / "releases/SmashPad-Android.apk"
    if not apk.is_file():
        raise web.HTTPNotFound(text="El APK todavía se está compilando.")
    return web.FileResponse(apk, headers={
        "Content-Type": "application/vnd.android.package-archive",
        "Content-Disposition": 'attachment; filename="SmashPad-Android.apk"'})


async def status(request):
    state = authenticated(request)
    return web.json_response(state.snapshot())


async def qr(request):
    local_only(request)
    state = authenticated(request)
    address = request.query.get("ip", state.addresses[0] if state.addresses else "127.0.0.1")
    if address not in state.addresses:
        raise web.HTTPBadRequest()
    target = (f"http://{address}:{state.port}/download/smash-pad.apk"
              if request.query.get("kind") == "apk"
              else f"http://{address}:{state.port}/pad#{state.token}")
    code = qrcode.make(target,
                       image_factory=qrcode.image.svg.SvgPathImage, border=3)
    data = io.BytesIO()
    code.save(data)
    return web.Response(body=data.getvalue(), content_type="image/svg+xml")


async def set_mode(request):
    local_only(request)
    state = authenticated(request)
    body = await request.json()
    if not isinstance(body, dict) or body.get("mode") not in {"game", "test"}:
        raise web.HTTPBadRequest()
    state.mode = body["mode"]
    state.requested.clear()
    state.reconcile()
    return web.json_response(state.snapshot())


async def profiles(request):
    local_only(request)
    state = authenticated(request)
    try:
        installer = install_dolphin_profiles if state.emulator == "dolphin" else install_profiles
        return web.json_response({"files": installer(), "emulator": state.emulator})
    except (OSError, RuntimeError) as exc:
        raise web.HTTPInternalServerError(text=str(exc)) from exc


async def set_emulator(request):
    local_only(request)
    state = authenticated(request)
    body = await request.json()
    selected = body.get("emulator") if isinstance(body, dict) else None
    if not isinstance(selected, str) or selected not in EMULATORS:
        raise web.HTTPBadRequest()
    if state.persist_settings:
        try:
            save_emulator(selected)
        except OSError as exc:
            raise web.HTTPInternalServerError(text=str(exc)) from exc
    state.sink.set_emulator(selected)
    state.emulator = selected
    state.requested.clear()
    state.reconcile()
    return web.json_response(state.snapshot())


async def stop_server(request):
    local_only(request)
    state = authenticated(request)
    asyncio.get_running_loop().call_later(0.2, state.stop.set)
    return web.json_response({"stopped": True})


async def websocket(request):
    state = authenticated(request)
    ws = web.WebSocketResponse(heartbeat=5, max_msg_size=2048, compress=False)
    await ws.prepare(request)
    if state.socket is not None:
        await ws.send_json({"type": "busy", "message": "Ya hay un celular conectado. Cierra su mando primero."})
        await ws.close(code=1008)
        return ws
    state.socket = ws
    agent = request.headers.get("User-Agent", "")
    state.client_name = ("Android · Flutter" if "SmashPad-Android" in agent
                         else "Android" if "Android" in agent else "Navegador")
    state.last_seen = time.monotonic()
    state.sequence = -1
    await ws.send_json({"type": "ready", **state.snapshot()})
    try:
        async for message in ws:
            if message.type != WSMsgType.TEXT:
                break
            try:
                body = json.loads(message.data)
                if not isinstance(body, dict):
                    raise ValueError
                if body.get("type") == "ping":
                    await ws.send_json({"type": "pong", "t": body.get("t"), **state.snapshot()})
                    continue
                actions, seq = body.get("buttons"), body.get("seq")
                if (body.get("type") != "state" or not isinstance(actions, list)
                        or len(actions) > len(KEYS) or type(seq) is not int
                        or any(not isinstance(key, str) or key not in KEYS for key in actions)):
                    raise ValueError
                if seq <= state.sequence:
                    continue
                state.sequence = seq
                state.last_seen = time.monotonic()
                state.requested = set(actions)
                state.events += 1
                state.reconcile()
            except (ValueError, TypeError):
                await ws.close(code=1008, message=b"Invalid input")
                break
    finally:
        if state.socket is ws:
            state.socket = None
            state.client_name = ""
            state.requested.clear()
            state.reconcile()
    return ws


async def lifecycle(app):
    state = app[STATE_KEY]

    async def watchdog():
        while True:
            state.reconcile()
            await asyncio.sleep(0.05)

    state.task = asyncio.create_task(watchdog())
    yield
    state.task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await state.task
    with contextlib.suppress(OSError):
        state.sink.release()


async def shutdown(app):
    state = app[STATE_KEY]
    if state.socket is not None:
        await state.socket.close(code=1001, message=b"Server shutting down")


def create_app(sink=None, token=None, port=8765, addresses=None, emulator="cemu", persist_settings=False):
    if emulator not in EMULATORS:
        raise ValueError("Emulador no válido")
    app = web.Application(middlewares=[local_origin], client_max_size=4096)
    app[STATE_KEY] = State(sink if sink is not None else WindowsInput(),
                           token or secrets.token_urlsafe(18), port,
                           addresses if addresses is not None else lan_addresses(), emulator, persist_settings)
    app.router.add_get("/", index)
    app.router.add_get("/pad", index)
    app.router.add_get("/api/bootstrap", bootstrap)
    app.router.add_post("/api/pair", pair_android)
    app.router.add_get("/download/smash-pad.apk", download_android)
    app.router.add_get("/api/status", status)
    app.router.add_get("/api/qr", qr)
    app.router.add_post("/api/mode", set_mode)
    app.router.add_post("/api/emulator", set_emulator)
    app.router.add_post("/api/profiles", profiles)
    app.router.add_post("/api/stop", stop_server)
    app.router.add_get("/ws", websocket)
    app.router.add_static("/assets", ROOT / "web", show_index=False)
    app.cleanup_ctx.append(lifecycle)
    app.on_shutdown.append(shutdown)
    return app


async def serve(args):
    app = create_app(port=args.port, emulator=saved_emulator(), persist_settings=True)
    state = app[STATE_KEY]
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    try:
        site = web.TCPSite(runner, "0.0.0.0", args.port)
        await site.start()
        runtime = ROOT / ".runtime"
        runtime.mkdir(exist_ok=True)
        session = {"pid": os.getpid(), "port": args.port, "token": state.token,
                   "pairCode": state.pair_code,
                   "dashboard": f"http://127.0.0.1:{args.port}/",
                   "urls": [f"http://{ip}:{args.port}/pad#{state.token}" for ip in state.addresses]}
        (runtime / "session.json").write_text(json.dumps(session, indent=2), encoding="utf-8")
        print("SMASH PAD - Mando Android", flush=True)
        print(f"Panel PC: {session['dashboard']}", flush=True)
        print(f"Codigo Android: {state.pair_code}", flush=True)
        for url in session["urls"]:
            print(f"Celular: {url}", flush=True)
        print("El mando solo envia teclas al emulador elegido en el panel (Cemu o Dolphin).", flush=True)
        if not args.no_browser:
            webbrowser.open(session["dashboard"])
        await state.stop.wait()
    finally:
        await runner.cleanup()


def main():
    parser = argparse.ArgumentParser(description="Smash Pad: mando Android por Wi-Fi")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    try:
        asyncio.run(serve(args))
    except KeyboardInterrupt:
        pass
    except OSError as exc:
        print(f"No se pudo iniciar: {exc}", flush=True)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
