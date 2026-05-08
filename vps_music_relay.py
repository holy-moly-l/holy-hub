from __future__ import annotations

import json
import threading
import time
from typing import Any
from urllib import error, request


DEFAULT_RELAY_SERVER_URL = "http://157.22.195.178:8788"
DEFAULT_RELAY_SECRET = "holyhub-relay-change-me"


class VpsMusicRelayClient:
    def __init__(self, controller: Any, server_url: str, secret: str) -> None:
        self.controller = controller
        self.server_url = server_url.rstrip("/")
        self.secret = secret
        self.thread: threading.Thread | None = None
        self.stop_event = threading.Event()
        self.last_command_id = 0
        self.last_error = ""
        self.last_ok_at = 0.0
        self.last_library_signature = ""

    def is_running(self) -> bool:
        return self.thread is not None and self.thread.is_alive() and not self.stop_event.is_set()

    def start(self) -> None:
        if self.is_running():
            return
        self.stop_event.clear()
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()

    def loop(self) -> None:
        while not self.stop_event.is_set():
            try:
                self.tick()
                self.last_error = ""
                self.last_ok_at = time.time()
                self.stop_event.wait(0.08)
            except Exception as exc:
                self.last_error = str(exc)
                self.stop_event.wait(0.35)

    def tick(self) -> None:
        pair_code = ""
        if getattr(self.controller, "mobile_music_server", None):
            pair_code = self.controller.mobile_music_server.pair_code
        library = self.controller.mobile_music_library_snapshot()
        library_signature = self.library_signature(library)
        payload = {
            "pair_code": pair_code,
            "library": library if library_signature != self.last_library_signature else None,
            "status": self.controller.mobile_music_status_snapshot(),
            "last_command_id": self.last_command_id,
        }
        if library_signature != self.last_library_signature:
            payload["library_full"] = True
            self.last_library_signature = library_signature
        data = self.post("/api/hub/update", payload, authorized=True)
        for command in data.get("commands", []):
            if not isinstance(command, dict):
                continue
            self.handle_command(command)
            self.last_command_id = max(self.last_command_id, int(command.get("id", 0) or 0))

    def library_signature(self, library: list[dict[str, Any]]) -> str:
        parts: list[str] = []
        for track in library:
            if not isinstance(track, dict):
                continue
            parts.append(
                "|".join(
                    (
                        str(track.get("id", "")),
                        str(track.get("title", "")),
                        str(track.get("duration_ms", "")),
                        "1" if track.get("favorite") else "0",
                    )
                )
            )
        return "\n".join(parts)

    def post(self, path: str, payload: dict[str, Any], authorized: bool = False) -> dict[str, Any]:
        headers = {"Content-Type": "application/json; charset=utf-8", "User-Agent": "Holy-Hub-PC"}
        if authorized:
            headers["X-Holy-Hub-Secret"] = self.secret
        req = request.Request(
            f"{self.server_url}{path}",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            method="POST",
            headers=headers,
        )
        try:
            with request.urlopen(req, timeout=10) as response:
                body = response.read().decode("utf-8")
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"VPS HTTP {exc.code}: {detail}") from exc
        data = json.loads(body) if body else {}
        if not data.get("ok"):
            raise RuntimeError(str(data.get("error", "VPS relay error")))
        return data

    def handle_command(self, command: dict[str, Any]) -> None:
        action = str(command.get("action", ""))
        payload = command.get("payload", {})
        if not isinstance(payload, dict):
            payload = {}
        if action == "play":
            self.controller.mobile_music_play_index(int(payload.get("index", -1)))
        elif action == "control":
            self.controller.mobile_music_control(str(payload.get("action", "")))
        elif action == "volume":
            self.controller.mobile_music_set_volume(int(payload.get("volume", 75)))
        elif action == "seek":
            self.controller.mobile_music_seek(int(payload.get("position_ms", 0)))
        elif action == "output":
            self.controller.mobile_music_set_output_device(str(payload.get("device", "")))
        elif action == "visualizer":
            self.controller.mobile_music_visualizer_interaction(
                str(payload.get("action", "")),
                float(payload.get("x", 0.5)),
                float(payload.get("y", 0.5)),
            )
        elif action == "favorite":
            self.controller.mobile_music_toggle_favorite(int(payload.get("index", -1)))
        elif action == "friday":
            self.controller.mobile_friday_command(str(payload.get("text", "")))
        elif action == "sync_pc_to_server":
            self.controller.mobile_music_sync_pc_to_server(
                self.server_url,
                self.secret,
                str(payload.get("username", "")),
            )
        elif action == "sync_server_to_pc":
            self.controller.mobile_music_sync_server_to_pc(
                self.server_url,
                self.secret,
                str(payload.get("username", "")),
            )
