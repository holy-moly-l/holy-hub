from __future__ import annotations

import hashlib
import hmac
import json
import mimetypes
import os
import re
import secrets
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from typing import Any
from urllib.parse import parse_qs, urlparse

from mobile_music_server import MOBILE_APP_HTML
from music_player_manager import OnlineMusicResult, audio_duration_ms, download_online_music, search_online_music, safe_filename


HOST = "0.0.0.0"
PORT = int(os.environ.get("HOLY_HUB_RELAY_PORT", "8788"))
HUB_SECRET = os.environ.get("HOLY_HUB_RELAY_SECRET", "holyhub-relay-change-me")
USERS_FILE = os.path.join(os.path.dirname(__file__), "relay_users.json")
MEDIA_ROOT = os.path.join(os.path.dirname(__file__), "relay_media")
PASSWORD_ITERATIONS = 210_000
MAX_UPLOAD_BYTES = 120 * 1024 * 1024
AUTO_PC_IMPORT_RETRY_SECONDS = int(os.environ.get("HOLY_HUB_AUTO_PC_IMPORT_RETRY_SECONDS", "600"))


def format_duration_text(duration_ms: int) -> str:
    total_seconds = max(0, int(duration_ms // 1000))
    minutes, seconds = divmod(total_seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}:{minutes:02}:{seconds:02}"
    return f"{minutes}:{seconds:02}"


def normalize_track_title(value: str) -> str:
    return " ".join(str(value or "").strip().casefold().split())


def default_user_status() -> dict[str, Any]:
    return {
        "current_index": None,
        "title": "",
        "state": "Серверная библиотека готова",
        "playing": False,
        "paused": False,
        "position_ms": 0,
        "length_ms": 0,
        "position_text": "0:00",
        "length_text": "0:00",
        "volume": 75,
        "output_device": "Сервер",
        "output_devices": ["Сервер"],
        "playback_target": "mobile",
        "visualizer": {"levels": [], "pulse": 0.04, "frame_ms": 16, "pointer": None, "ripples": []},
        "pc_online": False,
    }


def mobile_output_devices() -> list[str]:
    return ["Телефон"]


def normalize_username(value: str) -> str:
    return str(value).strip().casefold()


def public_username(value: str) -> str:
    return str(value).strip()


def hash_password(password: str, salt_hex: str | None = None) -> tuple[str, str]:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS)
    return salt.hex(), digest.hex()


def relay_mobile_html() -> str:
    html = MOBILE_APP_HTML
    html = html.replace(
        "<script>",
        '<script>window.__holyAuthRequired = true; window.__holyAutoPairCode = "online";</script>\n  <script>',
        1,
    )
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
        self.users = self.load_users()
        self.auth_sessions: dict[str, dict[str, Any]] = {}
        self.control_sessions: dict[str, dict[str, Any]] = {}
        self.search_cache: dict[str, list[dict[str, Any]]] = {}
        self.pc_library: list[dict[str, Any]] = []
        self.pc_status: dict[str, Any] = default_user_status()
        self.commands: list[dict[str, Any]] = []
        self.next_command_id = 1
        self.last_pc_seen = 0.0
        self.auto_pc_import_hash_by_user: dict[str, str] = {}
        self.auto_pc_import_last_queued_at: dict[str, float] = {}

    def load_users(self) -> dict[str, dict[str, Any]]:
        try:
            with open(USERS_FILE, "r", encoding="utf-8") as file:
                payload = json.load(file)
        except (OSError, json.JSONDecodeError):
            return {}
        users = payload.get("users", {}) if isinstance(payload, dict) else {}
        return users if isinstance(users, dict) else {}

    def save_users(self) -> None:
        os.makedirs(os.path.dirname(USERS_FILE), exist_ok=True)
        with open(USERS_FILE, "w", encoding="utf-8") as file:
            json.dump({"users": self.users}, file, ensure_ascii=False, indent=2)

    def ensure_user_record_locked(self, username: str) -> dict[str, Any]:
        key = normalize_username(username)
        record = self.users.get(key)
        if not isinstance(record, dict):
            raise KeyError(username)
        changed = False
        if not isinstance(record.get("library"), list):
            record["library"] = []
            changed = True
        if not isinstance(record.get("status"), dict):
            record["status"] = default_user_status()
            changed = True
        if not isinstance(record.get("downloads"), list):
            record["downloads"] = []
            changed = True
        if changed:
            self.save_users()
        return record

    def user_media_dir_locked(self, username: str) -> str:
        path = os.path.join(MEDIA_ROOT, normalize_username(username))
        os.makedirs(path, exist_ok=True)
        return path

    def sanitize_track_list_locked(self, username: str) -> list[dict[str, Any]]:
        record = self.ensure_user_record_locked(username)
        raw_library = record.get("library", [])
        sanitized: list[dict[str, Any]] = []
        for index, track in enumerate(raw_library if isinstance(raw_library, list) else []):
            if not isinstance(track, dict):
                continue
            title = str(track.get("title", "")).strip() or f"Трек {index + 1}"
            duration_ms = max(0, int(track.get("duration_ms", 0) or 0))
            file_name = str(track.get("file_name", "")).strip()
            sanitized.append(
                {
                    "id": index,
                    "title": title,
                    "duration_ms": duration_ms,
                    "duration_text": str(track.get("duration_text") or format_duration_text(duration_ms)),
                    "favorite": bool(track.get("favorite", False)),
                    "file_name": file_name,
                }
            )
        record["library"] = sanitized
        return [dict(track) for track in sanitized]

    def playback_target_locked(self, username: str) -> str:
        record = self.ensure_user_record_locked(username)
        status = record.get("status", {})
        target = str(status.get("playback_target", "mobile")).strip().lower() if isinstance(status, dict) else "mobile"
        return "pc" if target == "pc" else "mobile"

    def playback_target(self, username: str) -> str:
        with self.lock:
            return self.playback_target_locked(username)

    def sanitized_pc_library_locked(self) -> list[dict[str, Any]]:
        sanitized: list[dict[str, Any]] = []
        for index, track in enumerate(self.pc_library):
            if not isinstance(track, dict):
                continue
            title = str(track.get("title", "")).strip() or f"Трек {index + 1}"
            duration_ms = max(0, int(track.get("duration_ms", 0) or 0))
            sanitized.append(
                {
                    "id": index,
                    "title": title,
                    "duration_ms": duration_ms,
                    "duration_text": str(track.get("duration_text") or format_duration_text(duration_ms)),
                    "favorite": bool(track.get("favorite", False)),
                }
            )
        self.pc_library = sanitized
        return [dict(track) for track in sanitized]

    def status_with_track_locked(self, username: str) -> dict[str, Any]:
        target = self.playback_target_locked(username)
        if target == "pc":
            snapshot = dict(self.pc_status if isinstance(self.pc_status, dict) else default_user_status())
            if not self.pc_online():
                snapshot.update(
                    {
                        "state": "ПК не подключён",
                        "playing": False,
                        "paused": False,
                    }
                )
            snapshot["playback_target"] = "pc"
            snapshot["pc_online"] = self.pc_online()
            return snapshot
        record = self.ensure_user_record_locked(username)
        status = dict(record.get("status", {}))
        library = self.sanitize_track_list_locked(username)
        current_index = status.get("current_index")
        if not isinstance(current_index, int) or not (0 <= current_index < len(library)):
            current_index = None
        track = library[current_index] if current_index is not None else None
        length_ms = int(track.get("duration_ms", 0) or 0) if track else 0
        position_ms = max(0, int(status.get("position_ms", 0) or 0))
        if length_ms > 0:
            position_ms = min(position_ms, length_ms)
        else:
            position_ms = 0
        visualizer = status.get("visualizer", {})
        if not isinstance(visualizer, dict):
            visualizer = {}
        snapshot = default_user_status()
        snapshot.update(status)
        snapshot.update(
            {
                "current_index": current_index,
                "title": str(track.get("title", "")) if track else "",
                "length_ms": length_ms,
                "length_text": str(track.get("duration_text", "0:00")) if track else "0:00",
                "position_ms": position_ms,
                "position_text": format_duration_text(position_ms),
                "output_devices": mobile_output_devices(),
                "output_device": "Телефон",
                "playback_target": "mobile",
                "pc_online": self.pc_online(),
                "visualizer": {
                    "levels": list(visualizer.get("levels", []))[:180] if isinstance(visualizer.get("levels", []), list) else [],
                    "pulse": float(visualizer.get("pulse", 0.04) or 0.04),
                    "frame_ms": int(visualizer.get("frame_ms", 16) or 16),
                    "pointer": visualizer.get("pointer"),
                    "ripples": list(visualizer.get("ripples", []))[-8:] if isinstance(visualizer.get("ripples", []), list) else [],
                },
            }
        )
        record["status"] = snapshot
        return snapshot

    def register_user(self, username: str, password: str) -> tuple[bool, str, dict[str, str] | None]:
        clean_username = public_username(username)
        key = normalize_username(clean_username)
        if len(clean_username) < 3:
            return False, "Логин должен быть не короче 3 символов.", None
        if len(password) < 4:
            return False, "Пароль должен быть не короче 4 символов.", None
        with self.lock:
            if key in self.users:
                return False, "Такой пользователь уже существует.", None
            salt_hex, password_hash = hash_password(password)
            record = {
                "username": clean_username,
                "salt": salt_hex,
                "password_hash": password_hash,
                "created_at": time.time(),
                "library": [],
                "status": default_user_status(),
            }
            self.users[key] = record
            self.save_users()
            auth_token = self.create_auth_session(clean_username)
            return True, auth_token, {"username": clean_username}

    def login_user(self, username: str, password: str) -> tuple[bool, str, dict[str, str] | None]:
        key = normalize_username(username)
        with self.lock:
            record = self.users.get(key)
            if not record:
                return False, "Пользователь не найден.", None
            _salt_hex, password_hash = hash_password(password, str(record.get("salt", "")))
            if not hmac.compare_digest(password_hash, str(record.get("password_hash", ""))):
                return False, "Неверный пароль.", None
            auth_token = self.create_auth_session(str(record.get("username", username)))
            return True, auth_token, {"username": str(record.get("username", username))}

    def create_auth_session(self, username: str) -> str:
        auth_token = secrets.token_urlsafe(32)
        self.auth_sessions[auth_token] = {
            "username": username,
            "created_at": time.time(),
            "last_seen": time.time(),
        }
        return auth_token

    def create_control_session(self, username: str) -> str:
        token = secrets.token_urlsafe(24)
        self.control_sessions[token] = {
            "username": username,
            "created_at": time.time(),
            "last_seen": time.time(),
        }
        return token

    def serialize_search_result(self, result: OnlineMusicResult) -> dict[str, Any]:
        return {
            "title": result.title,
            "creator": result.creator,
            "identifier": result.identifier,
            "file_name": result.file_name,
            "download_url": result.download_url,
            "details_url": result.details_url,
            "license_url": result.license_url,
            "source": result.source,
            "media_type": result.media_type,
        }

    def deserialize_search_result(self, payload: dict[str, Any]) -> OnlineMusicResult:
        return OnlineMusicResult(
            title=str(payload.get("title", "")),
            creator=str(payload.get("creator", "")),
            identifier=str(payload.get("identifier", "")),
            file_name=str(payload.get("file_name", "")),
            download_url=str(payload.get("download_url", "")),
            details_url=str(payload.get("details_url", "")),
            license_url=str(payload.get("license_url", "")),
            source=str(payload.get("source", "")),
            media_type=str(payload.get("media_type", "audio")),
        )

    def authorized_user(self, auth_token: str) -> str:
        with self.lock:
            session = self.auth_sessions.get(auth_token)
            if not session:
                return ""
            session["last_seen"] = time.time()
            return str(session.get("username", ""))

    def logout_user(self, auth_token: str) -> None:
        with self.lock:
            session = self.auth_sessions.pop(auth_token, None)
            username = str(session.get("username", "")) if isinstance(session, dict) else ""
            self.control_sessions = {
                token: session
                for token, session in self.control_sessions.items()
                if normalize_username(str(session.get("username", ""))) != normalize_username(username)
            }
            if username:
                self.search_cache.pop(normalize_username(username), None)

    def update_from_hub(self, payload: dict[str, Any]) -> list[dict[str, Any]]:
        with self.lock:
            pair_code = str(payload.get("pair_code", "")).strip()
            self.pair_code = pair_code
            library = payload.get("library", None)
            status = payload.get("status", {})
            if isinstance(library, list):
                self.pc_library = library
            self.pc_status = status if isinstance(status, dict) else default_user_status()
            self.pc_status["pc_online"] = True
            self.last_pc_seen = time.time()
            last_id = int(payload.get("last_command_id", 0) or 0)
            self.commands = [command for command in self.commands if int(command["id"]) > last_id]
            if isinstance(library, list):
                self.queue_auto_pc_import_locked()
            return [dict(command) for command in self.commands]

    def pc_library_fingerprint_locked(self) -> str:
        digest = hashlib.sha256()
        for track in self.sanitized_pc_library_locked():
            title = normalize_track_title(track.get("title", ""))
            duration_ms = max(0, int(track.get("duration_ms", 0) or 0))
            digest.update(title.encode("utf-8", errors="ignore"))
            digest.update(b"\0")
            digest.update(str(duration_ms).encode("ascii"))
            digest.update(b"\n")
        return digest.hexdigest()

    def has_pending_command_locked(self, action: str, username: str) -> bool:
        normalized = normalize_username(username)
        for command in self.commands:
            if str(command.get("action", "")) != action:
                continue
            payload = command.get("payload", {})
            if isinstance(payload, dict) and normalize_username(str(payload.get("username", ""))) == normalized:
                return True
        return False

    def add_command_locked(self, action: str, payload: dict[str, Any]) -> None:
        command = {"id": self.next_command_id, "action": action, "payload": payload, "created_at": time.time()}
        self.next_command_id += 1
        self.commands.append(command)
        self.commands = self.commands[-120:]

    def queue_auto_pc_import_locked(self) -> None:
        if not self.pc_library:
            return
        library_hash = self.pc_library_fingerprint_locked()
        if not library_hash:
            return
        now = time.time()
        for record in self.users.values():
            if not isinstance(record, dict):
                continue
            username = str(record.get("username", "")).strip()
            if not username:
                continue
            key = normalize_username(username)
            if self.has_pending_command_locked("sync_pc_to_server", username):
                continue
            last_hash = self.auto_pc_import_hash_by_user.get(key, "")
            last_queued_at = self.auto_pc_import_last_queued_at.get(key, 0.0)
            if last_hash == library_hash and (now - last_queued_at) < AUTO_PC_IMPORT_RETRY_SECONDS:
                continue
            self.auto_pc_import_hash_by_user[key] = library_hash
            self.auto_pc_import_last_queued_at[key] = now
            self.add_command_locked("sync_pc_to_server", {"username": username, "automatic": True})

    def pc_online(self) -> bool:
        return (time.time() - self.last_pc_seen) < 5.0

    def pair(self, username: str, _code: str) -> tuple[bool, str]:
        with self.lock:
            self.ensure_user_record_locked(username)
            return True, self.create_control_session(username)

    def authorized(self, token: str, username: str) -> bool:
        with self.lock:
            session = self.control_sessions.get(token)
            if not session:
                return False
            session["last_seen"] = time.time()
            return normalize_username(str(session.get("username", ""))) == normalize_username(username)

    def snapshot_library(self, username: str) -> list[dict[str, Any]]:
        with self.lock:
            if self.playback_target_locked(username) == "pc":
                return self.sanitized_pc_library_locked()
            return self.sanitize_track_list_locked(username)

    def snapshot_status(self, username: str) -> dict[str, Any]:
        with self.lock:
            snapshot = dict(self.status_with_track_locked(username))
            snapshot["pc_online"] = self.pc_online()
            return snapshot

    def hub_snapshot_library(self, username: str) -> list[dict[str, Any]]:
        with self.lock:
            self.ensure_user_record_locked(username)
            return self.sanitize_track_list_locked(username)

    def find_existing_track_locked(self, username: str, title: str, duration_ms: int, file_name: str = "") -> dict[str, Any] | None:
        normalized_title = normalize_track_title(title)
        normalized_file = str(file_name or "").strip().casefold()
        expected_duration = max(0, int(duration_ms or 0))
        for track in self.sanitize_track_list_locked(username):
            existing_file = str(track.get("file_name", "")).strip().casefold()
            existing_title = normalize_track_title(track.get("title", ""))
            existing_duration = max(0, int(track.get("duration_ms", 0) or 0))
            if normalized_file and existing_file and normalized_file == existing_file:
                return dict(track)
            if normalized_title and existing_title == normalized_title and abs(existing_duration - expected_duration) <= 1500:
                return dict(track)
        return None

    def add_command(self, action: str, payload: dict[str, Any]) -> None:
        with self.lock:
            self.add_command_locked(action, payload)

    def set_playback_target(self, username: str, target: str) -> str:
        with self.lock:
            record = self.ensure_user_record_locked(username)
            status = dict(record.get("status", {}))
            safe_target = "pc" if str(target).strip().lower() == "pc" else "mobile"
            status["playback_target"] = safe_target
            if safe_target == "mobile":
                status["output_device"] = "Телефон"
                status["output_devices"] = mobile_output_devices()
                if not status.get("state"):
                    status["state"] = "Серверная библиотека готова"
            record["status"] = status
            self.save_users()
            return safe_target

    def mobile_sync_state(self, username: str, payload: dict[str, Any]) -> None:
        with self.lock:
            record = self.ensure_user_record_locked(username)
            status = self.status_with_track_locked(username)
            if self.playback_target_locked(username) != "mobile":
                return
            status["playback_target"] = "mobile"
            status["playing"] = bool(payload.get("playing", False))
            status["paused"] = bool(payload.get("paused", False))
            status["position_ms"] = max(0, int(payload.get("position_ms", status.get("position_ms", 0)) or 0))
            status["length_ms"] = max(0, int(payload.get("length_ms", status.get("length_ms", 0)) or 0))
            status["position_text"] = format_duration_text(status["position_ms"])
            status["length_text"] = format_duration_text(status["length_ms"])
            status["state"] = str(payload.get("state", status.get("state", "Готово"))).strip() or "Готово"
            if isinstance(payload.get("current_index"), int):
                status["current_index"] = int(payload["current_index"])
            if payload.get("title"):
                status["title"] = str(payload.get("title", ""))
            visualizer = payload.get("visualizer", {})
            if isinstance(visualizer, dict):
                status["visualizer"] = {
                    "levels": list(visualizer.get("levels", []))[:180] if isinstance(visualizer.get("levels", []), list) else [],
                    "pulse": float(visualizer.get("pulse", 0.04) or 0.04),
                    "frame_ms": int(visualizer.get("frame_ms", 16) or 16),
                    "pointer": visualizer.get("pointer"),
                    "ripples": list(visualizer.get("ripples", []))[-8:] if isinstance(visualizer.get("ripples", []), list) else [],
                }
            record["status"] = status

    def search_music(self, username: str, query: str, source: str) -> list[dict[str, Any]]:
        results = search_online_music(query, rows=12, source=source)
        serialized = [self.serialize_search_result(item) for item in results]
        with self.lock:
            self.ensure_user_record_locked(username)
            self.search_cache[normalize_username(username)] = serialized
        visible: list[dict[str, Any]] = []
        for index, item in enumerate(serialized):
            visible.append(
                {
                    "id": index,
                    "title": str(item.get("title", "")).strip(),
                    "creator": str(item.get("creator", "")).strip(),
                    "source": str(item.get("source", "")).strip(),
                    "media_type": str(item.get("media_type", "audio")),
                }
            )
        return visible

    def download_search_result(self, username: str, result_index: int) -> dict[str, Any]:
        with self.lock:
            cached = self.search_cache.get(normalize_username(username), [])
        if not (0 <= result_index < len(cached)):
            raise ValueError("Сначала выполните поиск и выберите результат.")
        result = self.deserialize_search_result(cached[result_index])
        destination_dir = self.user_media_dir_locked(username)
        saved_path = download_online_music(result, destination_dir)
        duration_ms = 0
        try:
            duration_ms = audio_duration_ms(saved_path)
        except Exception:
            duration_ms = 0
        track = {
            "title": os.path.splitext(os.path.basename(saved_path))[0],
            "duration_ms": duration_ms,
            "duration_text": format_duration_text(duration_ms),
            "favorite": False,
            "file_name": os.path.basename(saved_path),
            "source": result.source,
        }
        with self.lock:
            record = self.ensure_user_record_locked(username)
            library = self.sanitize_track_list_locked(username)
            library.append(track)
            record["library"] = library
            self.save_users()
            return dict(library[-1])

    def media_path(self, username: str, index: int) -> str:
        with self.lock:
            library = self.sanitize_track_list_locked(username)
            if not (0 <= index < len(library)):
                raise FileNotFoundError(index)
            file_name = str(library[index].get("file_name", "")).strip()
            if not file_name:
                raise FileNotFoundError(index)
            path = os.path.join(self.user_media_dir_locked(username), file_name)
        if not os.path.isfile(path):
            raise FileNotFoundError(path)
        return path

    def reserve_upload_target(self, username: str, original_name: str) -> tuple[str, str, str]:
        with self.lock:
            self.ensure_user_record_locked(username)
            media_dir = self.user_media_dir_locked(username)
        name = os.path.basename(str(original_name or "track")).strip()
        base, ext = os.path.splitext(name)
        ext = re.sub(r"[^a-zA-Z0-9.]", "", ext)[:10] or ".mp3"
        base = safe_filename(base or "track")
        file_name = f"{base}{ext}"
        path = os.path.join(media_dir, file_name)
        counter = 2
        while os.path.exists(path):
            file_name = f"{base} ({counter}){ext}"
            path = os.path.join(media_dir, file_name)
            counter += 1
        return path, file_name, base

    def register_uploaded_track(self, username: str, file_name: str, title: str, duration_ms: int, source: str = "Файл с телефона") -> dict[str, Any]:
        track = {
            "title": title,
            "duration_ms": max(0, int(duration_ms)),
            "duration_text": format_duration_text(duration_ms),
            "favorite": False,
            "file_name": file_name,
            "source": source,
        }
        with self.lock:
            record = self.ensure_user_record_locked(username)
            library = self.sanitize_track_list_locked(username)
            library.append(track)
            record["library"] = library
            self.save_users()
            return dict(library[-1])

    def register_uploaded_track_unique(
        self,
        username: str,
        file_name: str,
        title: str,
        duration_ms: int,
        source: str = "Р¤Р°Р№Р» СЃ С‚РµР»РµС„РѕРЅР°",
    ) -> tuple[dict[str, Any], bool]:
        with self.lock:
            self.ensure_user_record_locked(username)
            existing = self.find_existing_track_locked(username, title, duration_ms, file_name)
            if existing is not None:
                return existing, False
        return self.register_uploaded_track(username, file_name, title, duration_ms, source), True

    def mutate_user_state(self, username: str, action: str, payload: dict[str, Any]) -> None:
        with self.lock:
            record = self.ensure_user_record_locked(username)
            library = self.sanitize_track_list_locked(username)
            status = self.status_with_track_locked(username)
            persist = action != "visualizer"
            if action == "favorite":
                index = int(payload.get("index", -1))
                if 0 <= index < len(library):
                    library[index]["favorite"] = not bool(library[index].get("favorite"))
            elif action == "play":
                index = int(payload.get("index", -1))
                if 0 <= index < len(library):
                    track = library[index]
                    status.update(
                        {
                            "current_index": index,
                            "title": str(track.get("title", "")),
                            "playing": True,
                            "paused": False,
                            "state": "Играет из серверной библиотеки",
                            "position_ms": 0,
                            "position_text": "0:00",
                            "length_ms": int(track.get("duration_ms", 0) or 0),
                            "length_text": str(track.get("duration_text", "0:00")),
                        }
                    )
            elif action == "control":
                control = str(payload.get("action", "")).strip().lower()
                current_index = status.get("current_index")
                if control == "toggle":
                    if isinstance(current_index, int) and 0 <= current_index < len(library):
                        if status.get("playing") and not status.get("paused"):
                            status["paused"] = True
                            status["playing"] = False
                            status["state"] = "Пауза"
                        else:
                            status["paused"] = False
                            status["playing"] = True
                            status["state"] = "Играет из серверной библиотеки"
                    elif library:
                        track = library[0]
                        status.update(
                            {
                                "current_index": 0,
                                "title": str(track.get("title", "")),
                                "playing": True,
                                "paused": False,
                                "state": "Играет из серверной библиотеки",
                                "position_ms": 0,
                                "position_text": "0:00",
                                "length_ms": int(track.get("duration_ms", 0) or 0),
                                "length_text": str(track.get("duration_text", "0:00")),
                            }
                        )
                elif control in {"previous", "next"} and library:
                    step = -1 if control == "previous" else 1
                    base_index = current_index if isinstance(current_index, int) and 0 <= current_index < len(library) else 0
                    index = (base_index + step) % len(library)
                    track = library[index]
                    status.update(
                        {
                            "current_index": index,
                            "title": str(track.get("title", "")),
                            "playing": True,
                            "paused": False,
                            "state": "Играет из серверной библиотеки",
                            "position_ms": 0,
                            "position_text": "0:00",
                            "length_ms": int(track.get("duration_ms", 0) or 0),
                            "length_text": str(track.get("duration_text", "0:00")),
                        }
                    )
                elif control == "stop":
                    status.update({"playing": False, "paused": False, "position_ms": 0, "position_text": "0:00", "state": "Остановлено"})
            elif action == "volume":
                status["volume"] = max(0, min(100, int(payload.get("volume", 75))))
            elif action == "seek":
                length_ms = max(0, int(status.get("length_ms", 0) or 0))
                position_ms = max(0, int(payload.get("position_ms", 0)))
                if length_ms > 0:
                    position_ms = min(position_ms, length_ms)
                else:
                    position_ms = 0
                status["position_ms"] = position_ms
                status["position_text"] = format_duration_text(position_ms)
            elif action == "output":
                status["output_device"] = "Сервер"
                status["output_devices"] = ["Сервер"]
            elif action == "visualizer":
                visualizer = status.get("visualizer", {})
                if not isinstance(visualizer, dict):
                    visualizer = {}
                ripples = visualizer.get("ripples", [])
                if not isinstance(ripples, list):
                    ripples = []
                visualizer["pointer"] = {
                    "x": max(0.0, min(1.0, float(payload.get("x", 0.5)))),
                    "y": max(0.0, min(1.0, float(payload.get("y", 0.5)))),
                    "action": str(payload.get("action", "")),
                }
                ripples.append(
                    {
                        "x": visualizer["pointer"]["x"],
                        "y": visualizer["pointer"]["y"],
                        "life": 1.0,
                    }
                )
                visualizer["ripples"] = ripples[-8:]
                status["visualizer"] = visualizer
            record["library"] = library
            record["status"] = status
            if persist:
                self.save_users()


STATE = RelayState()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, _format: str, *_args: Any) -> None:
        return

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self.send_html(relay_mobile_html())
            return
        if parsed.path == "/api/hub/user_library":
            if self.headers.get("X-Holy-Hub-Secret", "") != HUB_SECRET:
                self.send_json({"ok": False, "error": "Нет доступа."}, status=403)
                return
            username = parse_qs(parsed.query).get("username", [""])[0]
            if not username:
                self.send_json({"ok": False, "error": "Не указан пользователь."}, status=400)
                return
            self.send_json({"ok": True, "tracks": STATE.hub_snapshot_library(username)})
            return
        if parsed.path == "/api/hub/user_media":
            if self.headers.get("X-Holy-Hub-Secret", "") != HUB_SECRET:
                self.send_json({"ok": False, "error": "Нет доступа."}, status=403)
                return
            params = parse_qs(parsed.query)
            username = params.get("username", [""])[0]
            try:
                index = int(params.get("index", ["-1"])[0])
                path = STATE.media_path(username, index)
            except (ValueError, FileNotFoundError):
                self.send_json({"ok": False, "error": "Файл не найден."}, status=404)
                return
            self.send_file(path)
            return
        if parsed.path == "/health":
            self.send_json({"ok": True, "pc_online": STATE.pc_online()})
            return
        if parsed.path == "/api/me":
            username = self.authorized_user()
            if not username:
                self.send_json({"ok": False, "error": "Нужен вход."}, status=401)
                return
            self.send_json({"ok": True, "user": {"username": username}})
            return
        if parsed.path == "/api/library":
            username = self.authorized_user()
            if not self.authorized_query(parsed.query, username):
                self.send_json({"ok": False, "error": "Неверный код или сессия истекла."}, status=403)
                return
            self.send_json({"ok": True, "tracks": STATE.snapshot_library(username)})
            return
        if parsed.path == "/api/status":
            username = self.authorized_user()
            if not self.authorized_query(parsed.query, username):
                self.send_json({"ok": False, "error": "Неверный код или сессия истекла."}, status=403)
                return
            snapshot = STATE.snapshot_status(username)
            snapshot["ok"] = True
            self.send_json(snapshot)
            return
        if parsed.path == "/api/media":
            username = self.authorized_user()
            if not self.authorized_query(parsed.query, username):
                self.send_json({"ok": False, "error": "Неверный код или сессия истекла."}, status=403)
                return
            params = parse_qs(parsed.query)
            try:
                index = int(params.get("index", ["-1"])[0])
                path = STATE.media_path(username, index)
            except (ValueError, FileNotFoundError):
                self.send_json({"ok": False, "error": "Файл не найден."}, status=404)
                return
            self.send_file(path)
            return
        self.send_json({"ok": False, "error": "Не найдено."}, status=404)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/api/hub/upload_to_user":
            if self.headers.get("X-Holy-Hub-Secret", "") != HUB_SECRET:
                self.send_json({"ok": False, "error": "Нет доступа."}, status=403)
                return
            params = parse_qs(parsed.query)
            username = params.get("username", [""])[0]
            raw_name = params.get("name", ["track.mp3"])[0]
            if not username:
                self.send_json({"ok": False, "error": "Не указан пользователь."}, status=400)
                return
            content_length = int(self.headers.get("Content-Length", "0") or "0")
            if content_length <= 0:
                self.send_json({"ok": False, "error": "Файл не передан."}, status=400)
                return
            if content_length > MAX_UPLOAD_BYTES:
                self.send_json({"ok": False, "error": "Файл слишком большой для загрузки."}, status=413)
                return
            target_path = ""
            try:
                target_path, file_name, title = STATE.reserve_upload_target(username, raw_name)
                remaining = content_length
                with open(target_path, "wb") as output:
                    while remaining > 0:
                        chunk = self.rfile.read(min(1024 * 256, remaining))
                        if not chunk:
                            break
                        output.write(chunk)
                        remaining -= len(chunk)
                if remaining > 0 or not os.path.isfile(target_path):
                    raise OSError("Файл пришёл не полностью.")
                try:
                    duration_ms = audio_duration_ms(target_path)
                except Exception:
                    duration_ms = 0
                track, created = STATE.register_uploaded_track_unique(username, file_name, title, duration_ms, source="Импорт с ПК")
                if not created and target_path and os.path.isfile(target_path):
                    os.remove(target_path)
            except Exception as exc:
                if target_path and os.path.isfile(target_path):
                    try:
                        os.remove(target_path)
                    except OSError:
                        pass
                self.send_json({"ok": False, "error": f"Не удалось загрузить файл: {exc}"}, status=400)
                return
            self.send_json({"ok": True, "track": track})
            return
        if parsed.path == "/api/upload":
            username = self.authorized_user()
            params = parse_qs(parsed.query)
            token = params.get("token", [""])[0]
            if not self.authorized_payload(token, username):
                self.send_json({"ok": False, "error": "Неверная сессия."}, status=403)
                return
            raw_name = params.get("name", ["track.mp3"])[0]
            content_length = int(self.headers.get("Content-Length", "0") or "0")
            if content_length <= 0:
                self.send_json({"ok": False, "error": "Файл не передан."}, status=400)
                return
            if content_length > MAX_UPLOAD_BYTES:
                self.send_json({"ok": False, "error": "Файл слишком большой для загрузки."}, status=413)
                return
            target_path = ""
            try:
                target_path, file_name, title = STATE.reserve_upload_target(username, raw_name)
                remaining = content_length
                with open(target_path, "wb") as output:
                    while remaining > 0:
                        chunk = self.rfile.read(min(1024 * 256, remaining))
                        if not chunk:
                            break
                        output.write(chunk)
                        remaining -= len(chunk)
                if remaining > 0 or not os.path.isfile(target_path):
                    raise OSError("Файл пришёл не полностью.")
                try:
                    duration_ms = audio_duration_ms(target_path)
                except Exception:
                    duration_ms = 0
                track, created = STATE.register_uploaded_track_unique(username, file_name, title, duration_ms)
                if not created and target_path and os.path.isfile(target_path):
                    os.remove(target_path)
            except Exception as exc:
                if target_path and os.path.isfile(target_path):
                    try:
                        os.remove(target_path)
                    except OSError:
                        pass
                self.send_json({"ok": False, "error": f"Не удалось загрузить файл: {exc}"}, status=400)
                return
            self.send_json({"ok": True, "track": track})
            return
        payload = self.read_payload()
        if parsed.path == "/api/hub/update":
            if self.headers.get("X-Holy-Hub-Secret", "") != HUB_SECRET:
                self.send_json({"ok": False, "error": "Нет доступа."}, status=403)
                return
            commands = STATE.update_from_hub(payload)
            self.send_json({"ok": True, "commands": commands})
            return
        if parsed.path == "/api/register":
            ok, value, user = STATE.register_user(str(payload.get("username", "")), str(payload.get("password", "")))
            if not ok:
                self.send_json({"ok": False, "error": value}, status=400)
                return
            self.send_json({"ok": True, "auth_token": value, "user": user or {}})
            return
        if parsed.path == "/api/login":
            ok, value, user = STATE.login_user(str(payload.get("username", "")), str(payload.get("password", "")))
            if not ok:
                self.send_json({"ok": False, "error": value}, status=401)
                return
            self.send_json({"ok": True, "auth_token": value, "user": user or {}})
            return
        if parsed.path == "/api/logout":
            auth_token = self.read_auth_token()
            if auth_token:
                STATE.logout_user(auth_token)
            self.send_json({"ok": True})
            return
        if parsed.path == "/api/pair":
            username = self.authorized_user()
            if not username:
                self.send_json({"ok": False, "error": "Сначала войдите в аккаунт."}, status=401)
                return
            ok, value = STATE.pair(username, str(payload.get("code", "")))
            if not ok:
                self.send_json({"ok": False, "error": value}, status=403)
                return
            self.send_json({"ok": True, "token": value})
            return
        token = str(payload.get("token", ""))
        username = self.authorized_user()
        if not self.authorized_payload(token, username):
            self.send_json({"ok": False, "error": "Неверная сессия."}, status=403)
            return
        if parsed.path == "/api/target":
            target = STATE.set_playback_target(username, str(payload.get("target", "mobile")))
            self.send_json({"ok": True, "target": target})
            return
        if parsed.path == "/api/mobile_sync":
            STATE.mobile_sync_state(username, payload)
            self.send_json({"ok": True})
            return
        if parsed.path == "/api/search":
            try:
                results = STATE.search_music(username, str(payload.get("query", "")), str(payload.get("source", "archive_audio")))
            except Exception as exc:
                self.send_json({"ok": False, "error": f"Поиск не удался: {exc}"}, status=400)
                return
            self.send_json({"ok": True, "results": results})
            return
        if parsed.path == "/api/download":
            try:
                track = STATE.download_search_result(username, int(payload.get("result_index", -1)))
            except Exception as exc:
                self.send_json({"ok": False, "error": f"Скачивание не удалось: {exc}"}, status=400)
                return
            self.send_json({"ok": True, "track": track})
            return
        if parsed.path == "/api/sync_library":
            direction = str(payload.get("direction", "")).strip().lower()
            if direction not in {"pc_to_server", "server_to_pc"}:
                self.send_json({"ok": False, "error": "Неизвестное направление синхронизации."}, status=400)
                return
            if not STATE.pc_online():
                self.send_json({"ok": False, "error": "ПК сейчас не подключён к серверу."}, status=409)
                return
            action = "sync_pc_to_server" if direction == "pc_to_server" else "sync_server_to_pc"
            STATE.add_command(action, {"username": username})
            self.send_json({"ok": True, "queued": True, "direction": direction})
            return
        server_actions = {
            "/api/play": "play",
            "/api/control": "control",
            "/api/volume": "volume",
            "/api/seek": "seek",
            "/api/output": "output",
            "/api/visualizer": "visualizer",
            "/api/favorite": "favorite",
        }
        relay_actions = {
            "/api/play": "play",
            "/api/control": "control",
            "/api/volume": "volume",
            "/api/seek": "seek",
            "/api/output": "output",
            "/api/visualizer": "visualizer",
            "/api/favorite": "favorite",
            "/api/friday": "friday",
        }
        if STATE.playback_target(username) == "mobile" and parsed.path in server_actions:
            STATE.mutate_user_state(username, server_actions[parsed.path], payload)
            self.send_json({"ok": True})
            return
        action = relay_actions.get(parsed.path)
        if not action:
            self.send_json({"ok": False, "error": "Не найдено."}, status=404)
            return
        STATE.add_command(action, payload)
        self.send_json({"ok": True})

    def read_auth_token(self) -> str:
        header = self.headers.get("Authorization", "").strip()
        if header.lower().startswith("bearer "):
            return header[7:].strip()
        return ""

    def authorized_user(self) -> str:
        return STATE.authorized_user(self.read_auth_token())

    def authorized_payload(self, control_token: str, username: str) -> bool:
        return bool(username) and STATE.authorized(control_token, username)

    def authorized_query(self, query: str, username: str) -> bool:
        params = parse_qs(query)
        return bool(username) and STATE.authorized(params.get("token", [""])[0], username)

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

    def send_file(self, path: str) -> None:
        file_size = os.path.getsize(path)
        content_type = mimetypes.guess_type(path)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(file_size))
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        with open(path, "rb") as file:
            while True:
                chunk = file.read(1024 * 256)
                if not chunk:
                    break
                self.wfile.write(chunk)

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
