from __future__ import annotations

import json
import os
import secrets
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from typing import Any
from urllib.parse import parse_qs, urlparse

from mobile_music_server import MOBILE_APP_HTML


HOST = "0.0.0.0"
PORT = int(os.environ.get("HOLY_HUB_RELAY_PORT", "8788"))
HUB_SECRET = os.environ.get("HOLY_HUB_RELAY_SECRET", "holyhub-relay-change-me")


def relay_mobile_html() -> str:
    html = MOBILE_APP_HTML
    html = html.replace('<div id="conn" class="pill">код</div>', '<div id="conn" class="pill">онлайн</div>')
    html = html.replace('<section id="pair" class="panel">', '<section id="pair" class="panel hidden">')
    html = html.replace("Код с ПК", "")
    html = html.replace("Откройте адрес из хаба через Cloudflare, Tailscale или одну локальную сеть.", "Пульт подключается через постоянный VPS.")
    html = html.replace(
        'const codeInput = el("code");',
        'const codeInput = el("code");\n    codeInput.value = "online";',
    )
    html = html.replace(
        'if (token) showRemote();',
        'localStorage.removeItem("holyMusicToken"); token = ""; pair();',
    )
    return html


class RelayState:
    def __init__(self) -> None:
        self.lock = Lock()
        self.pair_code = ""
        self.phone_token = secrets.token_urlsafe(24)
        self.library: list[dict[str, Any]] = []
        self.status: dict[str, Any] = {
            "current_index": None,
            "title": "",
            "state": "ПК не подключён",
            "playing": False,
            "paused": False,
            "position_ms": 0,
            "length_ms": 0,
            "position_text": "0:00",
            "length_text": "0:00",
            "volume": 75,
            "output_device": "Системное устройство",
            "output_devices": ["Системное устройство"],
            "visualizer": {"levels": [], "pulse": 0.04, "frame_ms": 16, "pointer": None, "ripples": []},
        }
        self.commands: list[dict[str, Any]] = []
        self.next_command_id = 1
        self.last_pc_seen = 0.0

    def update_from_hub(self, payload: dict[str, Any]) -> list[dict[str, Any]]:
        with self.lock:
            pair_code = str(payload.get("pair_code", "")).strip()
            if pair_code and pair_code != self.pair_code:
                self.phone_token = secrets.token_urlsafe(24)
            self.pair_code = pair_code
            library = payload.get("library", [])
            status = payload.get("status", {})
            self.library = library if isinstance(library, list) else []
            self.status = status if isinstance(status, dict) else {}
            self.status["pc_online"] = True
            self.last_pc_seen = time.time()
            last_id = int(payload.get("last_command_id", 0) or 0)
            self.commands = [command for command in self.commands if int(command["id"]) > last_id]
            return [dict(command) for command in self.commands]

    def pc_online(self) -> bool:
        return (time.time() - self.last_pc_seen) < 5.0

    def pair(self, _code: str) -> tuple[bool, str]:
        with self.lock:
            if not self.pc_online():
                return False, "ПК-хаб сейчас не подключён к серверу."
            return True, self.phone_token

    def authorized(self, token: str) -> bool:
        with self.lock:
            return bool(token) and token == self.phone_token

    def snapshot_library(self) -> list[dict[str, Any]]:
        with self.lock:
            return [dict(track) for track in self.library]

    def snapshot_status(self) -> dict[str, Any]:
        with self.lock:
            snapshot = dict(self.status)
            if not self.pc_online():
                snapshot.update(
                    {
                        "pc_online": False,
                        "state": "ПК не подключён",
                        "playing": False,
                        "paused": False,
                    }
                )
            return snapshot

    def add_command(self, action: str, payload: dict[str, Any]) -> None:
        with self.lock:
            command = {"id": self.next_command_id, "action": action, "payload": payload, "created_at": time.time()}
            self.next_command_id += 1
            self.commands.append(command)
            self.commands = self.commands[-120:]


STATE = RelayState()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, _format: str, *_args: Any) -> None:
        return

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self.send_html(relay_mobile_html())
            return
        if parsed.path == "/health":
            self.send_json({"ok": True, "pc_online": STATE.pc_online()})
            return
        if parsed.path == "/api/library":
            if not self.authorized_query(parsed.query):
                self.send_json({"ok": False, "error": "Неверный код или сессия истекла."}, status=403)
                return
            self.send_json({"ok": True, "tracks": STATE.snapshot_library()})
            return
        if parsed.path == "/api/status":
            if not self.authorized_query(parsed.query):
                self.send_json({"ok": False, "error": "Неверный код или сессия истекла."}, status=403)
                return
            snapshot = STATE.snapshot_status()
            snapshot["ok"] = True
            self.send_json(snapshot)
            return
        self.send_json({"ok": False, "error": "Не найдено."}, status=404)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        payload = self.read_payload()
        if parsed.path == "/api/hub/update":
            if self.headers.get("X-Holy-Hub-Secret", "") != HUB_SECRET:
                self.send_json({"ok": False, "error": "Нет доступа."}, status=403)
                return
            commands = STATE.update_from_hub(payload)
            self.send_json({"ok": True, "commands": commands})
            return
        if parsed.path == "/api/pair":
            ok, value = STATE.pair(str(payload.get("code", "")))
            if not ok:
                self.send_json({"ok": False, "error": value}, status=403)
                return
            self.send_json({"ok": True, "token": value})
            return
        token = str(payload.get("token", ""))
        if not STATE.authorized(token):
            self.send_json({"ok": False, "error": "Неверная сессия."}, status=403)
            return
        action_map = {
            "/api/play": "play",
            "/api/control": "control",
            "/api/volume": "volume",
            "/api/seek": "seek",
            "/api/output": "output",
            "/api/visualizer": "visualizer",
        }
        action = action_map.get(parsed.path)
        if not action:
            self.send_json({"ok": False, "error": "Не найдено."}, status=404)
            return
        STATE.add_command(action, payload)
        self.send_json({"ok": True})

    def authorized_query(self, query: str) -> bool:
        params = parse_qs(query)
        return STATE.authorized(params.get("token", [""])[0])

    def read_payload(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        raw = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            return {}
        return data if isinstance(data, dict) else {}

    def send_html(self, html_text: str) -> None:
        data = html_text.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, payload: dict[str, Any], status: int = 200) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Holy Hub relay listening on {HOST}:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
