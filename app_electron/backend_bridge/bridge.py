from __future__ import annotations

import argparse
import csv
import ctypes
import io
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any, Callable

BRIDGE_STARTED_AT = time.time()
PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


JsonDict = dict[str, Any]
BridgeHandler = Callable[[JsonDict], Any]
CacheEntry = tuple[float, Any]

_CACHE: dict[str, CacheEntry] = {}
_CACHE_LOCK = threading.Lock()
_INFLIGHT_CACHE_KEYS: dict[str, threading.Event] = {}


PENDING_METHODS = {
    "music.playTrack": "Needs a shared player runtime instead of a one-shot bridge process.",
    "music.pauseResume": "Needs a shared player runtime instead of a one-shot bridge process.",
    "music.nextTrack": "Needs a shared player runtime instead of a one-shot bridge process.",
    "music.previousTrack": "Needs a shared player runtime instead of a one-shot bridge process.",
    "music.seek": "Needs a shared player runtime instead of a one-shot bridge process.",
    "music.setVolume": "Needs a shared player runtime instead of a one-shot bridge process.",
    "music.setOutputDevice": "Needs a shared player runtime instead of a one-shot bridge process.",
    "remote.startMobileServer": "Needs shared long-lived runtime ownership.",
    "remote.stopMobileServer": "Needs shared long-lived runtime ownership.",
    "remote.startCloudflareTunnel": "Starts external tunnel process; needs lifecycle manager.",
    "remote.stopCloudflareTunnel": "Needs lifecycle manager.",
    "remote.publishGitHubMobileLink": "Writes remote GitHub gist; needs token validation and confirmation.",
    "remote.startVpsRelay": "Starts relay client; needs lifecycle manager.",
    "remote.stopVpsRelay": "Needs lifecycle manager.",
    "camera.start": "Camera control needs the long-lived runtime bridge.",
    "camera.stop": "Camera control needs the long-lived runtime bridge.",
    "camera.stopDrag": "Camera control needs the long-lived runtime bridge.",
    "camera.getStatus": "Camera control needs the long-lived runtime bridge.",
    "camera.updateConfig": "Camera control needs the long-lived runtime bridge.",
}


def ok(data: Any, method: str) -> JsonDict:
    return {
        "ok": True,
        "data": data,
        "error": None,
        "meta": {
            "method": method,
            "timestamp": time.time(),
            "bridgeVersion": "0.1.0",
        },
    }


def fail(code: str, message: str, method: str, details: Any | None = None) -> JsonDict:
    return {
        "ok": False,
        "data": None,
        "error": {
            "code": code,
            "message": message,
            "details": details,
        },
        "meta": {
            "method": method,
            "timestamp": time.time(),
            "bridgeVersion": "0.1.0",
        },
    }


def to_jsonable(value: Any) -> Any:
    if is_dataclass(value):
        return to_jsonable(asdict(value))
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_jsonable(item) for item in value]
    return value


def safe_call(name: str, callback: Callable[[], Any]) -> JsonDict:
    try:
        return {"ok": True, "data": to_jsonable(callback()), "error": None}
    except Exception as exc:  # noqa: BLE001 - bridge must isolate backend failures.
        return {
            "ok": False,
            "data": None,
            "error": {
                "code": exc.__class__.__name__,
                "message": str(exc),
            },
            "source": name,
        }


def cached_value(key: str, ttl_seconds: float, callback: Callable[[], Any]) -> Any:
    while True:
        now = time.time()
        with _CACHE_LOCK:
            cached = _CACHE.get(key)
            if cached and now - cached[0] < ttl_seconds:
                return cached[1]
            inflight = _INFLIGHT_CACHE_KEYS.get(key)
            if inflight is None:
                inflight = threading.Event()
                _INFLIGHT_CACHE_KEYS[key] = inflight
                break
        inflight.wait(timeout=max(0.1, ttl_seconds))

    try:
        value = callback()
        with _CACHE_LOCK:
            _CACHE[key] = (time.time(), value)
        return value
    finally:
        with _CACHE_LOCK:
            completed = _INFLIGHT_CACHE_KEYS.pop(key, None)
        if completed is not None:
            completed.set()


def cached_safe_call(name: str, ttl_seconds: float, callback: Callable[[], Any]) -> JsonDict:
    return cached_value(f"safe:{name}", ttl_seconds, lambda: safe_call(name, callback))


def require_confirmed(payload: JsonDict, action: str) -> None:
    if payload.get("confirmed") is not True:
        raise PermissionError(f"{action} requires confirmed=true after an explicit UI confirmation.")


def windows_memory_status() -> JsonDict | None:
    if os.name != "nt":
        return None

    class MemoryStatusEx(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    status = MemoryStatusEx()
    status.dwLength = ctypes.sizeof(MemoryStatusEx)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return None
    return {
        "memoryPercent": int(status.dwMemoryLoad),
        "totalPhysicalBytes": int(status.ullTotalPhys),
        "availablePhysicalBytes": int(status.ullAvailPhys),
    }


def windows_network_throughput() -> JsonDict | None:
    if os.name != "nt":
        return None

    powershell_command = """
$first = Get-NetAdapterStatistics | Select-Object Name,ReceivedBytes,SentBytes
Start-Sleep -Milliseconds 900
$second = Get-NetAdapterStatistics | Select-Object Name,ReceivedBytes,SentBytes
$rows = foreach ($item in $second) {
  $previous = $first | Where-Object Name -eq $item.Name | Select-Object -First 1
  if ($null -ne $previous) {
    $delta = (($item.ReceivedBytes + $item.SentBytes) - ($previous.ReceivedBytes + $previous.SentBytes))
    [PSCustomObject]@{
      Name = $item.Name
      DeltaBytes = $delta
    }
  }
}
$rows | ConvertTo-Json -Compress
""".strip()

    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", powershell_command],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8,
            check=True,
        )
        parsed = json.loads(result.stdout.strip() or "[]")
        rows = parsed if isinstance(parsed, list) else [parsed]
        positive_rows = [
            row for row in rows
            if isinstance(row, dict) and isinstance(row.get("DeltaBytes"), (int, float)) and row.get("DeltaBytes", 0) > 0
        ]
        if positive_rows:
            active_row = max(positive_rows, key=lambda row: float(row.get("DeltaBytes", 0)))
            total_bytes_per_second = sum(float(row.get("DeltaBytes", 0)) for row in positive_rows)
            active_bytes_per_second = float(active_row.get("DeltaBytes", 0))
            return {
                "interface": str(active_row.get("Name") or ""),
                "bytesPerSecond": round(active_bytes_per_second, 2),
                "mbps": round((active_bytes_per_second * 8) / 1_000_000, 2),
                "totalBytesPerSecond": round(total_bytes_per_second, 2),
                "totalMbps": round((total_bytes_per_second * 8) / 1_000_000, 2),
            }
    except Exception:
        pass

    try:
        result = subprocess.run(
            ["typeperf", r"\Network Interface(*)\Bytes Total/sec", "-si", "1", "-sc", "3"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=12,
            check=True,
        )
    except Exception:
        return None

    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if len(lines) < 3:
        return None

    try:
        reader = csv.reader(io.StringIO("\n".join(lines)))
        headers = next(reader)
    except Exception:
        return None

    interface_names: list[str] = []
    for header in headers[1:]:
        interface_name = header
        marker = r"Network Interface("
        suffix = r")\Bytes Total/sec"
        if marker in header and suffix in header:
            interface_name = header.split(marker, 1)[1].split(suffix, 1)[0]
        interface_names.append(interface_name)

    max_by_interface: dict[str, float] = {}
    sample_totals: list[float] = []
    for row in reader:
        row_total = 0.0
        for interface_name, value in zip(interface_names, row[1:]):
            try:
                bytes_per_second = float(value)
            except (TypeError, ValueError):
                continue
            if bytes_per_second < 0:
                continue
            row_total += bytes_per_second
            previous = max_by_interface.get(interface_name, 0.0)
            if bytes_per_second > previous:
                max_by_interface[interface_name] = bytes_per_second
        sample_totals.append(row_total)

    if not max_by_interface:
        return None

    active_interface, active_bytes_per_second = max(max_by_interface.items(), key=lambda item: item[1])
    total_bytes_per_second = max(sample_totals) if sample_totals else active_bytes_per_second
    return {
        "interface": active_interface,
        "bytesPerSecond": round(active_bytes_per_second, 2),
        "mbps": round((active_bytes_per_second * 8) / 1_000_000, 2),
        "totalBytesPerSecond": round(total_bytes_per_second, 2),
        "totalMbps": round((total_bytes_per_second * 8) / 1_000_000, 2),
    }


def count_audio_files(limit: int = 5000) -> JsonDict:
    return cached_value(f"music.count_audio_files:{limit}", 15.0, lambda: count_audio_files_uncached(limit))


def count_audio_files_uncached(limit: int = 5000) -> JsonDict:
    from music_player_manager import SUPPORTED_AUDIO_EXTENSIONS, default_music_roots

    extensions = set(SUPPORTED_AUDIO_EXTENSIONS)
    roots = [root for root in default_music_roots() if os.path.isdir(root)]
    count = 0
    truncated = False
    for root in roots:
        for current_root, _, files in os.walk(root):
            for file_name in files:
                if Path(file_name).suffix.lower() in extensions:
                    count += 1
                    if count >= limit:
                        truncated = True
                        break
            if truncated:
                break
        if truncated:
            break
    return {
        "roots": roots,
        "audioFileCount": count,
        "truncated": truncated,
    }


def music_library_limit(payload: JsonDict) -> int:
    raw_limit = payload.get("limit", 300)
    try:
        limit = int(raw_limit)
    except (TypeError, ValueError):
        limit = 300
    return max(1, min(limit, 1000))


def scan_music_library(payload: JsonDict) -> list[JsonDict]:
    from music_player_manager import SUPPORTED_AUDIO_EXTENSIONS, default_music_roots, track_title

    limit = music_library_limit(payload)
    extensions = set(SUPPORTED_AUDIO_EXTENSIONS)
    roots = [root for root in default_music_roots() if os.path.isdir(root)]
    tracks: list[JsonDict] = []
    seen: set[str] = set()

    for root in roots:
        for current_root, _, files in os.walk(root):
            files.sort(key=str.lower)
            for file_name in files:
                if Path(file_name).suffix.lower() not in extensions:
                    continue
                path = os.path.abspath(os.path.join(current_root, file_name))
                key = os.path.normcase(path)
                if key in seen:
                    continue
                seen.add(key)
                tracks.append(
                    {
                        "id": key,
                        "index": len(tracks),
                        "title": track_title(path),
                        "path": path,
                        "duration_ms": 0,
                    }
                )
                if len(tracks) >= limit:
                    return tracks

    return tracks


def get_app_status(_: JsonDict) -> JsonDict:
    return {
        "name": "Holy Hub",
        "status": "ok",
        "projectRoot": str(PROJECT_ROOT),
        "python": sys.version.split()[0],
        "platform": sys.platform,
        "bridgeUptimeSeconds": round(time.time() - BRIDGE_STARTED_AT, 3),
    }


def activity_time_label() -> str:
    return time.strftime("%H:%M:%S")


def get_activity(_: JsonDict) -> JsonDict:
    modules = cached_safe_call("hub.getModules", 30.0, lambda: get_modules({}))
    ready_modules = cached_safe_call("hub.getReadyModules", 30.0, lambda: get_ready_modules({}))
    library = cached_safe_call("music.count_audio_files", 15.0, count_audio_files)
    settings = read_assistant_settings_file()
    provider = str(settings.get("ai_provider", "openai")).strip() or "openai"

    module_count = len(modules.get("data") or []) if modules.get("ok") else 0
    ready_count = len(ready_modules.get("data") or []) if ready_modules.get("ok") else 0
    library_data = library.get("data") if library.get("ok") and isinstance(library.get("data"), dict) else {}
    audio_count = library_data.get("audioFileCount", 0)
    roots = library_data.get("roots", [])
    truncated = bool(library_data.get("truncated"))
    suffix = " scan truncated" if truncated else ""

    return {
        "items": [
            {
                "title": "Bridge online",
                "description": f"Python {sys.version.split()[0]} on {sys.platform}; project root is available.",
                "time": activity_time_label(),
            },
            {
                "title": "Hub registry loaded",
                "description": f"{ready_count} ready modules from {module_count} registered modules.",
                "time": activity_time_label(),
            },
            {
                "title": "Music library checked",
                "description": f"{audio_count} local audio files across {len(roots)} roots.{suffix}",
                "time": activity_time_label(),
            },
            {
                "title": "Assistant settings checked",
                "description": f"Provider: {provider}. Secret values stay masked outside the backend.",
                "time": activity_time_label(),
            },
        ],
        "note": "Activity is generated from read-only bridge diagnostics on demand.",
    }


def get_system_stats(_: JsonDict) -> JsonDict:
    from pc_profiles_manager import get_pc_load_status

    disk = shutil.disk_usage(PROJECT_ROOT.anchor or str(PROJECT_ROOT))
    memory = windows_memory_status()
    load = cached_safe_call("pc_profiles.get_pc_load_status", 12.0, get_pc_load_status)
    network = windows_network_throughput()
    if load.get("ok") and isinstance(load.get("data"), dict):
        load["data"]["network_mbps"] = network.get("totalMbps") if network else None
        load["data"]["network_interface"] = network.get("interface") if network else None
    return {
        "disk": {
            "root": PROJECT_ROOT.anchor or str(PROJECT_ROOT),
            "totalBytes": disk.total,
            "usedBytes": disk.used,
            "freeBytes": disk.free,
            "usedPercent": round((disk.used / disk.total) * 100, 1) if disk.total else None,
        },
        "memory": memory,
        "pcLoad": load,
        "network": network,
    }


def app_to_dict(app: Any) -> JsonDict:
    data = to_jsonable(app)
    if isinstance(data, dict):
        return data
    return {
        "app_id": getattr(app, "app_id", ""),
        "title": getattr(app, "title", ""),
        "subtitle": getattr(app, "subtitle", ""),
        "description": getattr(app, "description", ""),
        "category": getattr(app, "category", ""),
        "status": getattr(app, "status", ""),
        "action_label": getattr(app, "action_label", ""),
    }


def get_modules(_: JsonDict) -> list[JsonDict]:
    from hub import create_default_registry

    return cached_value("hub.modules", 30.0, lambda: [app_to_dict(app) for app in create_default_registry().all()])


def get_ready_modules(_: JsonDict) -> list[JsonDict]:
    from hub import create_default_registry

    return cached_value("hub.ready_modules", 30.0, lambda: [app_to_dict(app) for app in create_default_registry().ready()])


def get_assistant_status(_: JsonDict) -> JsonDict:
    settings = read_assistant_settings_file()
    provider = str(settings.get("ai_provider", "openai")).strip().lower() or "openai"
    openai_api_key = str(settings.get("openai_api_key", "") or os.environ.get("OPENAI_API_KEY", ""))
    return {
        "ready": True,
        "listening": False,
        "wakeWord": "пятница",
        "ai": {
            "enabled": provider == "ollama" or bool(openai_api_key),
            "provider": provider,
            "model": settings.get("ollama_model" if provider == "ollama" else "openai_model", ""),
            "hasApiKey": bool(openai_api_key),
        },
        "runtime": {
            "voiceLoopAttached": False,
            "note": "Electron bridge reports assistant settings; continuous voice loop status is not attached.",
        },
    }


def get_assistant_settings(_: JsonDict) -> JsonDict:
    return mask_secret_settings(read_assistant_settings_file())


def get_assistant_options(_: JsonDict) -> JsonDict:
    install_assistant_import_shims()

    try:
        from assistant import AI_PROVIDERS, DEFAULT_MODEL_DIRS, MODEL_ENV, SPECIAL_TTS_OPTIONS
    except Exception:
        AI_PROVIDERS = ("openai", "ollama")
        DEFAULT_MODEL_DIRS = []
        MODEL_ENV = "VOSK_MODEL_PATH"
        SPECIAL_TTS_OPTIONS = ()

    ai_providers = [{"label": str(provider).capitalize(), "value": str(provider)} for provider in AI_PROVIDERS]

    voice_options: list[JsonDict] = []
    seen_voice_values: set[str] = set()
    provider_values: set[str] = set()

    for label, value in SPECIAL_TTS_OPTIONS:
        voice_value = str(value).strip()
        if not voice_value or voice_value in seen_voice_values:
            continue
        provider = voice_value.split(":", 1)[0] if ":" in voice_value else "system"
        provider_values.add(provider)
        seen_voice_values.add(voice_value)
        voice_options.append(
            {
                "label": str(label),
                "value": voice_value,
                "provider": provider,
            }
        )

    try:
        import pyttsx3  # type: ignore[import-not-found]

        engine = pyttsx3.init()
        for index, voice in enumerate(engine.getProperty("voices") or []):
            voice_id = str(getattr(voice, "id", "") or "").strip()
            if not voice_id or voice_id in seen_voice_values:
                continue
            voice_name = str(getattr(voice, "name", "") or f"Voice {index + 1}").strip()
            seen_voice_values.add(voice_id)
            provider_values.add("system")
            voice_options.append(
                {
                    "label": f"System - {voice_name}",
                    "value": voice_id,
                    "provider": "system",
                }
            )
        if hasattr(engine, "stop"):
            try:
                engine.stop()
            except Exception:
                pass
    except Exception:
        pass

    provider_labels = {
        "system": "System",
        "edge-tts": "Edge TTS",
        "silero": "Silero TTS",
        "piper": "Piper",
    }
    tts_providers = [
        {
            "label": provider_labels.get(value, value),
            "value": value,
        }
        for value in ("system", "edge-tts", "silero", "piper")
        if value in provider_values or value == "system"
    ]

    settings = read_assistant_settings_file()
    vosk_candidates: list[Path] = []
    configured_vosk = str(settings.get("vosk_model_path", "") or "").strip()
    env_vosk = str(os.getenv(MODEL_ENV, "") or "").strip()
    if configured_vosk:
        vosk_candidates.append(Path(configured_vosk))
    if env_vosk:
        vosk_candidates.append(Path(env_vosk))
    for candidate in DEFAULT_MODEL_DIRS:
        path = Path(candidate)
        vosk_candidates.append(path if path.is_absolute() else PROJECT_ROOT / path)
    models_dir = PROJECT_ROOT / "models"
    if models_dir.is_dir():
        for child in sorted(models_dir.iterdir()):
            if child.is_dir() and child.name.lower().startswith("vosk-model"):
                vosk_candidates.append(child)

    vosk_models: list[JsonDict] = []
    seen_model_paths: set[str] = set()
    for candidate in vosk_candidates:
        try:
            resolved = str(candidate.resolve())
        except OSError:
            resolved = str(candidate)
        if resolved in seen_model_paths or not candidate.is_dir():
            continue
        seen_model_paths.add(resolved)
        vosk_models.append(
            {
                "label": candidate.name or resolved,
                "value": resolved,
            }
        )

    microphones: list[JsonDict] = []
    seen_devices: set[str] = set()
    try:
        import sounddevice as sd  # type: ignore[import-not-found]

        devices = sd.query_devices()
        hostapis = sd.query_hostapis()
        for index, device in enumerate(devices):
            if int(device.get("max_input_channels", 0) or 0) <= 0:
                continue
            device_id = str(index)
            if device_id in seen_devices:
                continue
            hostapi_index = int(device.get("hostapi", -1) or -1)
            hostapi_name = ""
            if 0 <= hostapi_index < len(hostapis):
                hostapi_name = str(hostapis[hostapi_index].get("name", "") or "").strip()
            name = str(device.get("name", f"Input {index}") or f"Input {index}").strip()
            label = f"{index}: {name}"
            if hostapi_name:
                label = f"{label} ({hostapi_name})"
            seen_devices.add(device_id)
            microphones.append(
                {
                    "label": label[:180],
                    "value": device_id,
                }
            )
    except Exception:
        pass

    return {
        "aiProviders": ai_providers,
        "ttsProviders": tts_providers,
        "ttsVoices": voice_options,
        "voskModels": vosk_models,
        "microphones": microphones,
        "limits": {
            "ttsRate": {"min": 120, "max": 190, "step": 1},
            "ttsVolume": {"min": 20, "max": 100, "step": 1},
        },
    }


def assistant_settings_path() -> Path:
    return PROJECT_ROOT / "assistant_settings.json"


def read_assistant_settings_file() -> JsonDict:
    settings_path = assistant_settings_path()
    if not settings_path.is_file():
        return {}
    try:
        with settings_path.open("r", encoding="utf-8") as settings_file:
            data = json.load(settings_file)
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def normalize_optional_text(value: Any, max_length: int = 500) -> str:
    return str(value or "").strip()[:max_length]


def normalize_base_url(value: Any) -> str:
    text = normalize_optional_text(value, 500).rstrip("/")
    if not text:
        return ""
    if not (text.startswith("http://") or text.startswith("https://")):
        raise ValueError("Base URL must start with http:// or https://.")
    return text


def clamp_number(value: Any, default: float, minimum: float, maximum: float) -> float:
    if value is None or value == "":
        number = default
    else:
        number = float(value)
    return max(minimum, min(maximum, number))


def normalize_assistant_settings_update(payload: JsonDict) -> JsonDict:
    update: JsonDict = {}

    if "ai_provider" in payload and payload.get("ai_provider") is not None:
        provider = normalize_optional_text(payload.get("ai_provider"), 32).lower()
        if provider not in {"openai", "ollama"}:
            raise ValueError("ai_provider must be openai or ollama.")
        update["ai_provider"] = provider

    if "openai_base_url" in payload and payload.get("openai_base_url") is not None:
        update["openai_base_url"] = normalize_base_url(payload.get("openai_base_url"))
    if "ollama_base_url" in payload and payload.get("ollama_base_url") is not None:
        update["ollama_base_url"] = normalize_base_url(payload.get("ollama_base_url"))

    for key in ("openai_model", "ollama_model", "vosk_model_path", "tts_provider", "tts_voice_id"):
        if key in payload and payload.get(key) is not None:
            update[key] = normalize_optional_text(payload.get(key), 500)

    if "microphone_device_id" in payload and payload.get("microphone_device_id") is not None:
        update["microphone_device_id"] = normalize_optional_text(payload.get("microphone_device_id"), 32)

    if "soundcloud_oauth_token" in payload and payload.get("soundcloud_oauth_token") is not None:
        update["soundcloud_oauth_token"] = normalize_optional_text(payload.get("soundcloud_oauth_token"), 3000)

    if "smartlife_endpoint" in payload and payload.get("smartlife_endpoint") is not None:
        update["smartlife_endpoint"] = normalize_base_url(payload.get("smartlife_endpoint"))
    if "smartlife_access_id" in payload and payload.get("smartlife_access_id") is not None:
        update["smartlife_access_id"] = normalize_optional_text(payload.get("smartlife_access_id"), 300)
    if "smartlife_access_secret" in payload and payload.get("smartlife_access_secret") is not None:
        update["smartlife_access_secret"] = normalize_optional_text(payload.get("smartlife_access_secret"), 3000)
    if "smartlife_devices" in payload and payload.get("smartlife_devices") is not None:
        devices = payload.get("smartlife_devices")
        if isinstance(devices, str):
            update["smartlife_devices"] = [
                {"id": item.strip(), "name": f"Лампа {index + 1}"}
                for index, item in enumerate(devices.split(","))
                if item.strip()
            ][:24]
        elif isinstance(devices, list):
            normalized_devices = []
            for index, item in enumerate(devices[:24]):
                if isinstance(item, str):
                    device_id = normalize_optional_text(item, 128)
                    name = f"Лампа {index + 1}"
                elif isinstance(item, dict):
                    device_id = normalize_optional_text(item.get("id") or item.get("device_id"), 128)
                    name = normalize_optional_text(item.get("name") or f"Лампа {index + 1}", 80)
                else:
                    continue
                if device_id:
                    normalized_devices.append({"id": device_id, "name": name})
            update["smartlife_devices"] = normalized_devices
        else:
            raise ValueError("smartlife_devices must be a comma-separated string or a list.")

    if "tts_rate" in payload and payload.get("tts_rate") is not None:
        update["tts_rate"] = int(round(clamp_number(payload.get("tts_rate"), 150, 120, 190)))
    if "tts_volume" in payload and payload.get("tts_volume") is not None:
        update["tts_volume"] = round(clamp_number(payload.get("tts_volume"), 0.92, 0.2, 1.0), 3)

    blocked = sorted(
        key
        for key in payload
        if key not in update
        and key
        not in {
            "ai_provider",
            "openai_base_url",
            "ollama_base_url",
            "openai_model",
            "ollama_model",
            "vosk_model_path",
            "tts_provider",
            "tts_voice_id",
            "microphone_device_id",
            "soundcloud_oauth_token",
            "smartlife_endpoint",
            "smartlife_access_id",
            "smartlife_access_secret",
            "smartlife_devices",
            "tts_rate",
            "tts_volume",
        }
    )
    if any(is_secret_key(key) for key in blocked):
        raise ValueError("Secret fields cannot be updated through this bridge method.")

    return update


def write_assistant_settings_file(settings: JsonDict) -> None:
    settings_path = assistant_settings_path()
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = settings_path.with_suffix(f"{settings_path.suffix}.tmp")
    with temp_path.open("w", encoding="utf-8", newline="\n") as settings_file:
        json.dump(settings, settings_file, ensure_ascii=False, indent=2, sort_keys=True)
        settings_file.write("\n")
    os.replace(temp_path, settings_path)


def is_secret_key(key: str) -> bool:
    lowered = key.lower()
    return any(marker in lowered for marker in ("api_key", "token", "secret", "password"))


def mask_secret_settings(settings: JsonDict) -> JsonDict:
    masked = dict(settings)
    for key, value in list(masked.items()):
        if is_secret_key(key) and value:
            masked[key] = "***"
    return masked


def update_assistant_settings(payload: JsonDict) -> JsonDict:
    update = normalize_assistant_settings_update(payload)
    current_settings = read_assistant_settings_file()
    current_settings.update(update)
    write_assistant_settings_file(current_settings)
    return {
        "saved": True,
        "updatedKeys": sorted(update),
        "settings": mask_secret_settings(current_settings),
    }


class BridgeTextAssistant:
    def __init__(self) -> None:
        self.messages: list[str] = []
        self.mute_tts = True

    def say(self, text: str) -> None:
        self.messages.append(str(text))


def install_assistant_import_shims() -> None:
    import importlib.util
    import types

    if importlib.util.find_spec("pyttsx3") is None and "pyttsx3" not in sys.modules:
        pyttsx3_stub = types.ModuleType("pyttsx3")

        class DummyTtsEngine:
            def say(self, _text: str) -> None:
                return

            def runAndWait(self) -> None:  # noqa: N802 - mirrors pyttsx3 API.
                return

            def setProperty(self, _name: str, _value: Any) -> None:  # noqa: N802 - mirrors pyttsx3 API.
                return

            def getProperty(self, name: str) -> list[Any]:  # noqa: N802 - mirrors pyttsx3 API.
                return [] if name == "voices" else []

        pyttsx3_stub.init = lambda: DummyTtsEngine()  # type: ignore[attr-defined]
        sys.modules["pyttsx3"] = pyttsx3_stub

    if importlib.util.find_spec("sounddevice") is None and "sounddevice" not in sys.modules:
        sounddevice_stub = types.ModuleType("sounddevice")
        sounddevice_stub.query_devices = lambda *_, **__: []  # type: ignore[attr-defined]
        sounddevice_stub.query_hostapis = lambda *_, **__: []  # type: ignore[attr-defined]
        sys.modules["sounddevice"] = sounddevice_stub

    if importlib.util.find_spec("vosk") is None and "vosk" not in sys.modules:
        vosk_stub = types.ModuleType("vosk")

        class DummyVoskObject:
            def __init__(self, *_args: Any, **_kwargs: Any) -> None:
                return

        vosk_stub.KaldiRecognizer = DummyVoskObject  # type: ignore[attr-defined]
        vosk_stub.Model = DummyVoskObject  # type: ignore[attr-defined]
        sys.modules["vosk"] = vosk_stub


def send_assistant_text_command(payload: JsonDict) -> JsonDict:
    install_assistant_import_shims()
    from assistant import AI_AGENT, handle_command, normalize_speech_command

    text = normalize_optional_text(payload.get("text") or payload.get("command"), 2000)
    if not text:
        raise ValueError("assistant.sendTextCommand requires text.")

    assistant = BridgeTextAssistant()
    started_at = time.time()
    AI_AGENT.reload_settings()
    keep_running = handle_command(text, assistant) if not bool(payload.get("dryRun")) else True
    normalized = normalize_speech_command(text)
    return {
        "accepted": True,
        "normalized": normalized,
        "keepRunning": keep_running,
        "messages": assistant.messages,
        "reply": assistant.messages[-1] if assistant.messages else "",
        "durationMs": int((time.time() - started_at) * 1000),
    }


def get_music_status(_: JsonDict) -> JsonDict:
    library = cached_safe_call("music.count_audio_files", 15.0, count_audio_files)
    return {
        "ready": True,
        "playerAttached": False,
        "state": "stopped",
        "currentTrack": None,
        "positionMs": 0,
        "durationMs": 0,
        "volume": None,
        "library": library,
        "note": "Use the runtime bridge for stateful playback control; one-shot bridge status is read-only.",
    }


def get_music_library(payload: JsonDict) -> list[JsonDict]:
    return scan_music_library(payload)


def normalize_music_search_payload(payload: JsonDict) -> tuple[str, str, int]:
    query = normalize_optional_text(payload.get("query"), 160)
    source = normalize_optional_text(payload.get("source") or "archive_audio", 32)
    if source not in {"archive_audio", "youtube", "spotiflyer", "soundbound", "soundcloud"}:
        raise ValueError("music.searchOnline source must be archive_audio, youtube, spotiflyer, soundbound, or soundcloud.")

    raw_rows = payload.get("rows", 5)
    try:
        rows = int(raw_rows)
    except (TypeError, ValueError):
        rows = 5
    rows = max(1, min(rows, 5))
    return query, source, rows


def online_music_result_to_ui(result: Any, index: int) -> JsonDict:
    data = to_jsonable(result)
    if not isinstance(data, dict):
        return {}

    identifier = str(data.get("identifier") or data.get("id") or index)
    details_url = str(data.get("details_url") or data.get("url") or "")
    return {
        "id": identifier,
        "title": str(data.get("title") or identifier),
        "creator": str(data.get("creator") or ""),
        "source": str(data.get("source") or ""),
        "duration": "",
        "url": details_url,
        "identifier": identifier,
        "file_name": str(data.get("file_name") or ""),
        "download_url": str(data.get("download_url") or ""),
        "details_url": details_url,
        "license_url": str(data.get("license_url") or ""),
        "media_type": str(data.get("media_type") or ""),
    }


def search_online_music_bridge(payload: JsonDict) -> list[JsonDict]:
    from music_player_manager import search_online_music

    query, source, rows = normalize_music_search_payload(payload)
    if not query:
        return []
    if source in EXTERNAL_MUSIC_DOWNLOADERS:
        results = search_online_music(query, rows=rows, source="archive_audio")
        provider_label = str(EXTERNAL_MUSIC_DOWNLOADERS[source]["label"])
        items = [item for index, result in enumerate(results) if (item := online_music_result_to_ui(result, index))]
        for item in items:
            item["source"] = f"{provider_label} mode"
            item["download_provider"] = source
        return items
    results = search_online_music(query, rows=rows, source=source)
    return [item for index, result in enumerate(results) if (item := online_music_result_to_ui(result, index))]


def default_music_download_dir() -> Path:
    return Path.home() / "Music" / "Holy Hub Downloads"


EXTERNAL_MUSIC_DOWNLOADERS: dict[str, JsonDict] = {
    "spotiflyer": {
        "label": "SpotiFlyer",
    },
    "soundbound": {
        "label": "Soundbound",
    },
}


def normalize_download_provider(payload: JsonDict) -> str:
    provider = normalize_optional_text(payload.get("provider") or payload.get("downloadProvider") or "direct", 32).lower()
    if provider in {"", "archive", "internet_archive", "direct"}:
        return "direct"
    if provider not in EXTERNAL_MUSIC_DOWNLOADERS:
        raise ValueError("music.downloadOnline provider must be direct, spotiflyer, or soundbound.")
    return provider


def validate_archive_download_url(value: Any) -> str:
    from urllib.parse import urlparse

    url = normalize_optional_text(value, 2000)
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.netloc.lower() != "archive.org" or not parsed.path.startswith("/download/"):
        raise ValueError("music.downloadOnline only accepts https://archive.org/download/ URLs.")
    return url


def validate_archive_details_url(value: Any) -> str:
    from urllib.parse import urlparse

    url = normalize_optional_text(value, 2000)
    if not url:
        return ""
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.netloc.lower() != "archive.org" or not parsed.path.startswith("/details/"):
        raise ValueError("details_url must be an https://archive.org/details/ URL.")
    return url


def validate_soundcloud_download_url(value: Any) -> str:
    from urllib.parse import urlparse

    url = normalize_optional_text(value, 2000)
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.netloc.lower() != "api.soundcloud.com" or not parsed.path.startswith("/tracks/"):
        raise ValueError("SoundCloud download_url must be an https://api.soundcloud.com/tracks/... URL.")
    if not parsed.path.endswith("/download"):
        raise ValueError("SoundCloud download_url must point to the official /download endpoint.")
    return url


def validate_soundcloud_details_url(value: Any) -> str:
    from urllib.parse import urlparse

    url = normalize_optional_text(value, 2000)
    if not url:
        return ""
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.netloc.lower() != "soundcloud.com":
        raise ValueError("SoundCloud details_url must be an https://soundcloud.com/... URL.")
    return url


def validate_download_file_name(value: Any) -> str:
    from music_player_manager import SUPPORTED_AUDIO_EXTENSIONS, safe_filename

    raw_name = normalize_optional_text(value, 260)
    file_name = os.path.basename(raw_name)
    extension = Path(file_name).suffix.lower()
    if not file_name or file_name != raw_name or extension not in set(SUPPORTED_AUDIO_EXTENSIONS):
        raise ValueError("Downloaded file must have a supported audio extension and no path separators.")
    safe_stem = safe_filename(Path(file_name).stem)
    return f"{safe_stem}{extension}"


def online_download_result_from_payload(payload: JsonDict) -> Any:
    from music_player_manager import OnlineMusicResult

    result = payload.get("result")
    if not isinstance(result, dict):
        raise ValueError("music.downloadOnline requires a result object.")

    media_type = normalize_optional_text(result.get("media_type"), 64).lower()
    source = normalize_optional_text(result.get("source") or payload.get("source"), 120).lower()
    if media_type == "youtube" or "youtube" in source:
        raise ValueError("YouTube results are search-only and cannot be downloaded by this bridge method.")

    if media_type == "soundcloud" or "soundcloud" in source:
        file_name = validate_download_file_name(result.get("file_name"))
        download_url = validate_soundcloud_download_url(result.get("download_url"))
        details_url = validate_soundcloud_details_url(result.get("details_url") or result.get("url"))
        identifier = normalize_optional_text(result.get("identifier") or result.get("id") or Path(file_name).stem, 300)
        title = normalize_optional_text(result.get("title") or Path(file_name).stem, 300)
        return OnlineMusicResult(
            title=title,
            creator=normalize_optional_text(result.get("creator"), 300),
            identifier=identifier,
            file_name=file_name,
            download_url=download_url,
            details_url=details_url,
            license_url=normalize_optional_text(result.get("license_url"), 1000),
            source="SoundCloud",
            media_type="soundcloud",
        )

    file_name = validate_download_file_name(result.get("file_name"))
    download_url = validate_archive_download_url(result.get("download_url"))
    details_url = validate_archive_details_url(result.get("details_url") or result.get("url"))
    identifier = normalize_optional_text(result.get("identifier") or result.get("id") or Path(file_name).stem, 300)
    title = normalize_optional_text(result.get("title") or Path(file_name).stem, 300)

    return OnlineMusicResult(
        title=title,
        creator=normalize_optional_text(result.get("creator"), 300),
        identifier=identifier,
        file_name=file_name,
        download_url=download_url,
        details_url=details_url,
        license_url=normalize_optional_text(result.get("license_url"), 1000),
        source=normalize_optional_text(result.get("source") or "Internet Archive Audio", 120),
        media_type=normalize_optional_text(result.get("media_type") or "audio", 64),
    )


def download_online_music_bridge(payload: JsonDict) -> JsonDict:
    from music_player_manager import download_online_music, download_soundcloud_music

    provider = normalize_download_provider(payload)
    destination_dir = default_music_download_dir()
    result = online_download_result_from_payload(payload)
    if bool(payload.get("dryRun")):
        return {
            "saved": False,
            "dryRun": True,
            "provider": provider,
            "destinationDir": str(destination_dir),
            "fileName": result.file_name,
            "title": result.title,
        }

    target_path = (
        download_soundcloud_music(result, str(destination_dir))
        if result.media_type == "soundcloud"
        else download_online_music(result, str(destination_dir))
    )
    return {
        "saved": True,
        "provider": provider,
        "path": target_path,
        "destinationDir": str(destination_dir),
        "title": result.title,
        "note": "Downloaded by Holy Hub built-in downloader without requiring external SpotiFlyer/Soundbound apps.",
    }


def get_profiles_status(_: JsonDict) -> JsonDict:
    from pc_profiles_manager import get_pc_load_status, get_work_apps, list_steam_games

    return {
        "pcLoad": cached_safe_call("pc_profiles.get_pc_load_status", 12.0, get_pc_load_status),
        "workApps": cached_safe_call("profiles.get_work_apps", 30.0, lambda: get_work_apps()),
        "steamGames": cached_safe_call("profiles.list_steam_games", 30.0, lambda: list_steam_games()),
        "activeProfile": None,
        "note": "Launch/profile activation actions are available through confirmed bridge calls.",
    }


def get_work_apps(_: JsonDict) -> list[JsonDict]:
    from pc_profiles_manager import get_work_apps as read_work_apps

    return to_jsonable(read_work_apps())


def get_steam_games(_: JsonDict) -> list[JsonDict]:
    from pc_profiles_manager import list_steam_games

    return to_jsonable(list_steam_games())


def profile_payload_id(payload: JsonDict) -> str:
    return normalize_optional_text(payload.get("id") or payload.get("appId") or payload.get("app_id"), 160)


def launch_work_app_bridge(payload: JsonDict) -> JsonDict:
    from pc_profiles_manager import get_work_apps as read_work_apps, launch_work_app

    require_confirmed(payload, "profiles.launchWorkApp")
    app_id = profile_payload_id(payload)
    apps = read_work_apps()
    app = next((item for item in apps if str(item.app_id) == app_id), None)
    if app is None:
        raise ValueError("Work app id is not in the getWorkApps allowlist.")
    return {
        "message": launch_work_app(app),
        "appId": app.app_id,
        "title": app.title,
    }


def launch_steam_game_bridge(payload: JsonDict) -> JsonDict:
    from pc_profiles_manager import launch_steam_game, list_steam_games

    require_confirmed(payload, "profiles.launchSteamGame")
    game_id = profile_payload_id(payload)
    games = list_steam_games()
    game = next((item for item in games if str(item.app_id) == game_id), None)
    if game is None:
        raise ValueError("Steam game id is not in the getSteamGames allowlist.")
    return {
        "message": launch_steam_game(game),
        "appId": game.app_id,
        "name": game.name,
    }


def activate_work_profile_bridge(payload: JsonDict) -> JsonDict:
    from pc_profiles_manager import launch_work_apps
    from v2rayn_manager import enable_vpn, find_v2rayn_root, get_default_route, list_routes
    from zapret_manager import find_zapret_root, remove_services

    require_confirmed(payload, "profiles.activateWorkProfile")
    zapret_message = remove_services(find_zapret_root())
    vpn_root = find_v2rayn_root()
    route = get_default_route(list_routes(vpn_root))
    vpn_message = enable_vpn(route, vpn_root)
    work_messages = launch_work_apps()
    return {
        "activeProfile": "work",
        "zapret": zapret_message,
        "vpn": vpn_message,
        "workApps": work_messages,
    }


def activate_game_profile_bridge(payload: JsonDict) -> JsonDict:
    from v2rayn_manager import disable_vpn, find_v2rayn_root
    from zapret_manager import find_zapret_root, get_default_strategy, install_strategy, list_strategies

    require_confirmed(payload, "profiles.activateGameProfile")
    vpn_message = disable_vpn(find_v2rayn_root())
    zapret_root = find_zapret_root()
    strategy = get_default_strategy(list_strategies(zapret_root))
    zapret_message = install_strategy(strategy, zapret_root) if strategy else "Zapret strategy not found."
    return {
        "activeProfile": "game",
        "vpn": vpn_message,
        "zapret": zapret_message,
        "strategy": to_jsonable(strategy) if strategy else None,
    }


def get_network_status(_: JsonDict) -> JsonDict:
    from v2rayn_manager import get_status as get_vpn_status
    from zapret_manager import get_status as get_zapret_status

    return {
        "vpn": cached_safe_call("network.get_vpn_status", 12.0, get_vpn_status),
        "zapret": cached_safe_call("network.get_zapret_status", 12.0, get_zapret_status),
    }


def get_vpn_routes(_: JsonDict) -> list[JsonDict]:
    from v2rayn_manager import list_routes

    return to_jsonable(list_routes())


def get_zapret_strategies(_: JsonDict) -> list[JsonDict]:
    from zapret_manager import list_strategies

    return to_jsonable(list_strategies())


def route_from_payload(payload: JsonDict) -> Any:
    from v2rayn_manager import find_v2rayn_root, get_default_route, list_routes

    root = find_v2rayn_root()
    routes = list_routes(root)
    raw_route = payload.get("route")
    route_id = normalize_optional_text(payload.get("routeId") or payload.get("id"), 200)
    if isinstance(raw_route, dict):
        route_id = normalize_optional_text(raw_route.get("route_id") or raw_route.get("id") or route_id, 200)
    if route_id:
        route = next((item for item in routes if str(item.route_id) == route_id), None)
        if route is None:
            raise ValueError("VPN route id is not in the getVpnRoutes allowlist.")
        return root, route
    return root, get_default_route(routes)


def start_v2rayn_bridge(payload: JsonDict) -> JsonDict:
    from v2rayn_manager import start_v2rayn

    require_confirmed(payload, "network.startV2rayN")
    return {"message": start_v2rayn()}


def enable_vpn_bridge(payload: JsonDict) -> JsonDict:
    from v2rayn_manager import enable_vpn

    require_confirmed(payload, "network.enableVpn")
    root, route = route_from_payload(payload)
    return {
        "message": enable_vpn(route, root),
        "route": to_jsonable(route) if route else None,
    }


def disable_vpn_bridge(payload: JsonDict) -> JsonDict:
    from v2rayn_manager import disable_vpn

    require_confirmed(payload, "network.disableVpn")
    return {"message": disable_vpn()}


def strategy_from_payload(payload: JsonDict) -> Any:
    from zapret_manager import find_zapret_root, get_default_strategy, list_strategies

    root = find_zapret_root()
    strategies = list_strategies(root)
    raw_strategy = payload.get("strategy")
    raw_id = payload.get("id") or payload.get("strategyId")
    if isinstance(raw_strategy, dict):
        raw_id = raw_strategy.get("id") or raw_strategy.get("index") or raw_strategy.get("filename") or raw_id
    strategy_id = normalize_optional_text(raw_id, 260)
    if strategy_id:
        strategy = next(
            (
                item
                for item in strategies
                if strategy_id in {str(item.index), item.filename, item.display_name, item.path}
            ),
            None,
        )
        if strategy is None:
            raise ValueError("Zapret strategy id is not in the getZapretStrategies allowlist.")
        return root, strategy
    return root, get_default_strategy(strategies)


def install_zapret_strategy_bridge(payload: JsonDict) -> JsonDict:
    from zapret_manager import install_strategy

    require_confirmed(payload, "network.installZapretStrategy")
    root, strategy = strategy_from_payload(payload)
    if strategy is None:
        raise ValueError("Zapret strategy not found.")
    return {
        "message": install_strategy(strategy, root),
        "strategy": to_jsonable(strategy),
    }


def remove_zapret_services_bridge(payload: JsonDict) -> JsonDict:
    from zapret_manager import remove_services

    require_confirmed(payload, "network.removeZapretServices")
    return {"message": remove_services()}


def get_remote_status(_: JsonDict) -> JsonDict:
    from vps_music_relay import DEFAULT_RELAY_SERVER_URL

    return {
        "mobileServer": {
            "attached": False,
            "running": False,
            "note": "MobileMusicServer currently needs a GUI/controller runtime; bridge lifecycle adapter is pending.",
        },
        "cloudflareTunnel": {
            "attached": False,
            "running": False,
        },
        "vpsRelay": {
            "attached": False,
            "running": False,
            "defaultServerUrl": DEFAULT_RELAY_SERVER_URL,
        },
        "githubMobileLink": {
            "configured": bool(os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")),
        },
    }


def not_implemented(method_name: str) -> BridgeHandler:
    def handler(_: JsonDict) -> JsonDict:
        return {
            "implemented": False,
            "reason": PENDING_METHODS[method_name],
        }

    return handler


METHODS: dict[str, BridgeHandler] = {
    "app.getAppStatus": get_app_status,
    "app.getActivity": get_activity,
    "app.getSystemStats": get_system_stats,
    "hub.getModules": get_modules,
    "hub.getReadyModules": get_ready_modules,
    "assistant.getStatus": get_assistant_status,
    "assistant.getSettings": get_assistant_settings,
    "assistant.getOptions": get_assistant_options,
    "assistant.sendTextCommand": send_assistant_text_command,
    "assistant.updateSettings": update_assistant_settings,
    "music.getStatus": get_music_status,
    "music.getLibrary": get_music_library,
    "music.searchOnline": search_online_music_bridge,
    "music.downloadOnline": download_online_music_bridge,
    "profiles.getStatus": get_profiles_status,
    "profiles.getWorkApps": get_work_apps,
    "profiles.getSteamGames": get_steam_games,
    "profiles.launchWorkApp": launch_work_app_bridge,
    "profiles.launchSteamGame": launch_steam_game_bridge,
    "profiles.activateWorkProfile": activate_work_profile_bridge,
    "profiles.activateGameProfile": activate_game_profile_bridge,
    "network.getStatus": get_network_status,
    "network.getVpnRoutes": get_vpn_routes,
    "network.getZapretStrategies": get_zapret_strategies,
    "network.startV2rayN": start_v2rayn_bridge,
    "network.enableVpn": enable_vpn_bridge,
    "network.disableVpn": disable_vpn_bridge,
    "network.installZapretStrategy": install_zapret_strategy_bridge,
    "network.removeZapretServices": remove_zapret_services_bridge,
    "remote.getStatus": get_remote_status,
}

for pending_method in PENDING_METHODS:
    METHODS[pending_method] = not_implemented(pending_method)


def call_method(method: str, payload: JsonDict | None = None) -> JsonDict:
    if method not in METHODS:
        return fail(
            "METHOD_NOT_ALLOWED",
            f"Bridge method '{method}' is not in the allowlist.",
            method,
            {"allowedMethods": sorted(METHODS)},
        )
    try:
        return ok(to_jsonable(METHODS[method](payload or {})), method)
    except Exception as exc:  # noqa: BLE001 - JSON boundary must never leak tracebacks as process crashes.
        return fail(
            exc.__class__.__name__,
            str(exc),
            method,
            {"traceback": traceback.format_exc(limit=8)},
        )


def parse_payload(raw_payload: str | None) -> JsonDict:
    if not raw_payload:
        return {}
    try:
        payload = json.loads(raw_payload)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Payload is not valid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object.")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Holy Hub Electron backend bridge")
    parser.add_argument("method", help="Allowlisted bridge method name")
    parser.add_argument("payload", nargs="?", help="Optional JSON object payload")
    args = parser.parse_args(argv)

    try:
        payload = parse_payload(args.payload)
        response = call_method(args.method, payload)
    except Exception as exc:  # noqa: BLE001
        response = fail(exc.__class__.__name__, str(exc), args.method)

    print(json.dumps(response, ensure_ascii=False, separators=(",", ":")))
    return 0 if response.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
